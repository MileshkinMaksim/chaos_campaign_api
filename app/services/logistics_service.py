import math
from typing import Optional, Tuple
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import InsufficientSupportPointsError
from app.db.models.contract import SignedContractModel
from app.db.models.force import ForceModel, MechUnitModel, UnitStatus
from app.db.models.track_log import LogCategory, LogEventType
from app.schemas.logistics import RansomUnitRequest, RearmRequest, SalvageResolutionRequest, ScrapUnitRequest
from app.services.log_service import TrackLogService


class LogisticsService:
    @staticmethod
    async def get_active_contract(db: AsyncSession, force_id: str) -> Optional[SignedContractModel]:
        stmt = (
            select(SignedContractModel)
            .where(SignedContractModel.force_id == force_id, SignedContractModel.status == "ACTIVE")
            .order_by(SignedContractModel.signed_at.desc())
        )
        return (await db.execute(stmt)).scalars().first()

    @staticmethod
    def calculate_repair_base_cost(unit: MechUnitModel) -> int:
        """Таблица SP Activity Cost Table (стр. 33 книги)."""
        status = unit.status
        if status == UnitStatus.OPERATIONAL.value:
            return 0
        if status == UnitStatus.ARMOR_DAMAGE.value:
            base = math.ceil(unit.tonnage / 2)
        elif status == UnitStatus.STRUCTURE_DAMAGE.value:
            base = unit.tonnage * 2
        elif status == UnitStatus.CRIPPLED.value:
            base = unit.tonnage * 3
        elif status == UnitStatus.DESTROYED.value:
            base = unit.tonnage * 5
        else:
            raise ValueError(f"Юнит со статусом '{status}' не подлежит ремонту.")

        if unit.is_clan_tech:
            base = math.ceil(base * 1.5)
        return base

    @staticmethod
    def apply_support_rights_coverage(
        total_cost: int, contract: Optional[SignedContractModel]
    ) -> Tuple[int, int]:
        """
        Возвращает (employer_covered_sp, player_payable_sp).
        Правило (стр. 31): Straight 100% или Battle (любой %) покрывают 100% ремонта/лечения/БК.
        Straight X% покрывает X%.
        """
        if not contract or total_cost <= 0:
            return 0, total_cost

        terms = contract.terms_json or {}
        support_type = terms.get("support_rights", "None")
        support_pct = int(terms.get("support_rights_percent", 0))

        if support_type == "Battle" or (support_type == "Straight" and support_pct >= 100):
            return total_cost, 0
        if support_type == "Straight" and support_pct > 0:
            covered = math.floor(total_cost * support_pct / 100)
            return covered, max(0, total_cost - covered)
        return 0, total_cost

    @staticmethod
    def deduct_repair_sp(force: ForceModel, payable_sp: int) -> Tuple[int, int]:
        """
        Списывает SP с приоритетом использования целевых SP от Exchange (restricted_repair_sp).
        Возвращает (spent_from_exchange, spent_from_warchest).
        """
        total_available = force.restricted_repair_sp + force.support_points
        if total_available < payable_sp:
            raise InsufficientSupportPointsError(required=payable_sp, available=total_available)

        from_exchange = min(force.restricted_repair_sp, payable_sp)
        from_warchest = payable_sp - from_exchange
        force.restricted_repair_sp -= from_exchange
        force.support_points -= from_warchest
        return from_exchange, from_warchest

    @classmethod
    async def repair_unit(cls, db: AsyncSession, force: ForceModel, unit_id: str) -> ForceModel:
        unit = next((u for u in force.units if u.id == unit_id), None)
        if not unit:
            raise ValueError("Боевая единица не найдена в составе отряда.")
        if unit.status == UnitStatus.OPERATIONAL.value:
            raise ValueError("Техника уже полностью боеспособна (Operational).")
        if unit.status == UnitStatus.TRULY_DESTROYED.value:
            raise ValueError("Техника полностью уничтожена (Truly destroyed) и ремонту не подлежит.")

        prev_status = unit.status
        base_cost = cls.calculate_repair_base_cost(unit)
        contract = await cls.get_active_contract(db, force.id)
        covered_sp, payable_sp = cls.apply_support_rights_coverage(base_cost, contract)

        from_ex, from_wc = cls.deduct_repair_sp(force, payable_sp)
        unit.status = UnitStatus.OPERATIONAL.value
        db.add_all([force, unit])

        TrackLogService.record_event(
            db=db,
            force_id=force.id,
            contract_id=contract.id if contract else None,
            category=LogCategory.NON_COMBAT,
            event_type=LogEventType.REPAIR_EXECUTED,
            title=f"Ремонт: {unit.chassis} {unit.model}",
            description=(
                f"Статус: {prev_status} → Operational. Полная стоимость: {base_cost} SP "
                f"(покрытие нанимателя: {covered_sp} SP, оплачено отрядом: {payable_sp} SP"
                f"{f', из них {from_ex} Exchange SP' if from_ex else ''})."
            ),
            sp_delta=-from_wc,
            metadata={"unit_id": unit.id, "prev_status": prev_status, "base_cost": base_cost, "covered_sp": covered_sp},
        )
        await db.commit()
        await db.refresh(force)
        return force

    @classmethod
    async def rearm_unit(cls, db: AsyncSession, force: ForceModel, req: RearmRequest) -> ForceModel:
        unit = next((u for u in force.units if u.id == req.unit_id), None)
        if not unit:
            raise ValueError("Боевая единица не найдена в составе отряда.")

        std_rate = 20 if req.is_alpha_strike else 10
        base_cost = req.tons_standard * std_rate + req.tons_advanced * 100
        if base_cost <= 0:
            raise ValueError("Укажите количество тонн боекомплекта для пополнения.")

        contract = await cls.get_active_contract(db, force.id)
        covered_sp, payable_sp = cls.apply_support_rights_coverage(base_cost, contract)
        from_ex, from_wc = cls.deduct_repair_sp(force, payable_sp)
        db.add(force)

        TrackLogService.record_event(
            db=db,
            force_id=force.id,
            contract_id=contract.id if contract else None,
            category=LogCategory.NON_COMBAT,
            event_type=LogEventType.REPAIR_EXECUTED,
            title=f"Пополнение БК (Rearm): {unit.chassis} {unit.model}",
            description=(
                f"Стандарт: {req.tons_standard} т, Advanced: {req.tons_advanced} т. "
                f"Стоимость: {base_cost} SP (наниматель: {covered_sp} SP, отряд: {payable_sp} SP)."
            ),
            sp_delta=-from_wc,
        )
        await db.commit()
        await db.refresh(force)
        return force

    @classmethod
    async def resolve_salvage(
        cls, db: AsyncSession, force: ForceModel, req: SalvageResolutionRequest
    ) -> ForceModel:
        """
        Обработка трофеев после боя по правилам Salvage / Exchange (стр. 31–32):
        - Цена трофея (Salvage Value) = BV2 // 2.
        - При Exchange: выкуп запрещён, игрок получает 25% Salvage Value в restricted_repair_sp.
        - При Percent/Full/None: игрок получает salvage_rights_percent% от общей суммы Salvage Value в Warchest,
          а выбранные трофеи может выкупить в ангар по цене BV2 // 2 (в статусе Destroyed).
        """
        contract = await cls.get_active_contract(db, force.id)
        terms = contract.terms_json if contract else {}
        salvage_mode = terms.get("salvage_rights", "Percent")
        salvage_pct = int(terms.get("salvage_rights_percent", 50)) if contract else 100

        total_salvage_value = sum(item.bv2 // 2 for item in req.items)

        if salvage_mode == "Exchange":
            if any(item.action == "BUY_TO_FORCE" for item in req.items):
                raise ValueError("При условиях контракта 'Exchange' выкуп трофейной техники запрещён правилами.")
            exchange_sp = math.floor(total_salvage_value * 0.25)
            force.restricted_repair_sp += exchange_sp
            db.add(force)

            TrackLogService.record_event(
                db=db,
                force_id=force.id,
                contract_id=contract.id if contract else None,
                category=LogCategory.NON_COMBAT,
                event_type=LogEventType.SALVAGE_PROCESSED,
                title=f"Обмен трофеев (Exchange): +{exchange_sp} ремонтных SP",
                description=(
                    f"Сдано трофеев на {total_salvage_value} SP. По условиям Exchange зачислено 25% "
                    f"({exchange_sp} SP) на ремонт и лечение в текущем месяце."
                ),
                sp_delta=0,
            )
            await db.commit()
            await db.refresh(force)
            return force

        # Стандартный режим: сначала наниматель выплачивает долю трофеев деньгами (Salvage Pool SP)
        salvage_payout_sp = math.floor(total_salvage_value * salvage_pct / 100)
        buyout_items = [item for item in req.items if item.action == "BUY_TO_FORCE"]
        buyout_cost_sp = sum(item.bv2 // 2 for item in buyout_items)

        net_sp_delta = salvage_payout_sp - buyout_cost_sp
        if force.support_points + net_sp_delta < 0:
            raise InsufficientSupportPointsError(
                required=buyout_cost_sp, available=force.support_points + salvage_payout_sp
            )

        force.support_points += net_sp_delta

        bought_names = []
        for item in buyout_items:
            new_unit = MechUnitModel(
                force_id=force.id,
                chassis=item.chassis,
                model=item.model,
                tonnage=item.tonnage,
                weight_class=item.weight_class.value,
                bv2=item.bv2,
                is_clan_tech=item.is_clan_tech,
                status=UnitStatus.DESTROYED.value,  # Трофей требует восстановления
            )
            db.add(new_unit)
            bought_names.append(f"{item.chassis} {item.model} ({item.bv2 // 2} SP)")

        db.add(force)
        TrackLogService.record_event(
            db=db,
            force_id=force.id,
            contract_id=contract.id if contract else None,
            category=LogCategory.NON_COMBAT,
            event_type=LogEventType.SALVAGE_PROCESSED,
            title="Распределение боевых трофеев (Salvage)",
            description=(
                f"Оценка трофеев: {total_salvage_value} SP. Доля по контракту ({salvage_pct}%): +{salvage_payout_sp} SP. "
                f"Выкуплено в ангар: {', '.join(bought_names) if bought_names else 'нет'} (-{buyout_cost_sp} SP)."
            ),
            sp_delta=net_sp_delta,
        )
        await db.commit()
        await db.refresh(force)
        return force

    @classmethod
    async def ransom_own_unit(cls, db: AsyncSession, force: ForceModel, req: RansomUnitRequest) -> ForceModel:
        """Выкуп собственной потерянной техники в конце контракта за BV2 / 2 (стр. 32)."""
        ransom_cost = req.bv2 // 2
        if force.support_points < ransom_cost:
            raise InsufficientSupportPointsError(required=ransom_cost, available=force.support_points)

        contract = await cls.get_active_contract(db, force.id)
        force.support_points -= ransom_cost
        restored_unit = MechUnitModel(
            force_id=force.id,
            chassis=req.chassis,
            model=req.model,
            tonnage=req.tonnage,
            weight_class=req.weight_class.value,
            bv2=req.bv2,
            is_clan_tech=req.is_clan_tech,
            status=UnitStatus.DESTROYED.value,
        )
        db.add_all([force, restored_unit])

        TrackLogService.record_event(
            db=db,
            force_id=force.id,
            contract_id=contract.id if contract else None,
            category=LogCategory.NON_COMBAT,
            event_type=LogEventType.SALVAGE_PROCESSED,
            title=f"Выкуп техники (Ransom): {req.chassis} {req.model}",
            description=f"Техника выкуплена за {ransom_cost} SP (Salvage Price) в состоянии Destroyed.",
            sp_delta=-ransom_cost,
        )
        await db.commit()
        await db.refresh(force)
        return force

    @classmethod
    async def scrap_unit(cls, db: AsyncSession, force: ForceModel, unit_id: str) -> ForceModel:
        """
        FR-12: Продажа/утилизация техники.
        - Truly destroyed -> утилизация за 0 SP.
        - Остальные статусы -> продажа/разбор за BV2 // 2 SP.
        """
        unit_stmt = select(MechUnitModel).where(
            MechUnitModel.id == unit_id,
            MechUnitModel.force_id == force.id,
        )
        unit = (await db.execute(unit_stmt)).scalar_one_or_none()
        if not unit:
            raise ValueError("Боевая единица не найдена в составе отряда.")

        contract = await cls.get_active_contract(db, force.id)
        unit_status = unit.status.value if hasattr(unit.status, "value") else unit.status
        is_truly_destroyed = unit_status == UnitStatus.TRULY_DESTROYED.value
        sp_refund = 0 if is_truly_destroyed else (unit.bv2 // 2)

        if sp_refund > 0:
            force.support_points += sp_refund

        title = (
            f"Утилизация лома: {unit.chassis} {unit.model}"
            if is_truly_destroyed
            else f"Продажа техники: {unit.chassis} {unit.model}"
        )
        description = (
            f"Полностью уничтоженный юнит ({unit_status}) списан в утиль без возврата SP."
            if is_truly_destroyed
            else f"Юнит в статусе {unit_status} продан/разобран за {sp_refund} SP (50% от {unit.bv2} BV2)."
        )

        TrackLogService.record_event(
            db=db,
            force_id=force.id,
            contract_id=contract.id if contract else None,
            category=LogCategory.NON_COMBAT,
            event_type=LogEventType.UNIT_SCRAPPED,
            title=title,
            description=description,
            sp_delta=sp_refund,
            metadata={
                "unit_id": unit.id,
                "chassis": unit.chassis,
                "model": unit.model,
                "prev_status": unit_status,
                "bv2": unit.bv2,
            },
        )

        await db.delete(unit)
        db.add(force)
        await db.commit()

        stmt = (
            select(ForceModel)
            .where(ForceModel.id == force.id)
            .options(selectinload(ForceModel.units), selectinload(ForceModel.pilots))
            .execution_options(populate_existing=True)
        )
        return (await db.execute(stmt)).scalar_one()