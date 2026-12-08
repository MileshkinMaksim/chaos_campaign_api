from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sqlalchemy.orm.attributes import flag_modified

from app.core.exceptions import InsufficientSupportPointsError
from app.core.exceptions import InsufficientXPError
from app.db.models.force import ForceModel
from app.db.models.pilot import PilotModel
from app.db.models.contract import SignedContractModel
from app.db.models.track_log import LogCategory, LogEventType
from app.services.log_service import TrackLogService
from app.services.logistics_service import LogisticsService
from app.schemas.pilot import (
    AbilityUpgrade,
    EdgeUpgrade,
    PilotUpgradeRequest,
    SkillUpgrade,
    HealPilotRequest, 
    HirePilotRequest, 
    PilotType,
)

# Нелинейные таблицы стоимости прокачки пилотов (в XP) согласно спецификации v3.0
GUNNERY_UPGRADE_COSTS = {4: 300, 3: 700, 2: 1200, 1: 2200}
PILOTING_UPGRADE_COSTS = {5: 100, 4: 200, 3: 700, 2: 1200}
EDGE_UPGRADE_COSTS = {
    1: 60, 2: 120, 3: 200, 4: 300, 5: 420,
    6: 560, 7: 720, 8: 900, 9: 1100
}
SPA_COST_TABLE = [60, 180, 360, 600, 900]

HIRE_COSTS = {
        PilotType.MECHWARRIOR: 100,   # Non-named MechWarrior/Crew = 100 SP
        PilotType.NAMED_PILOT: 150,   # Named Pilot = 150 SP
        PilotType.BATTLE_ARMOR: 20,   # Battle Armor Trooper = 20 SP
    }


class PilotService:
    @staticmethod
    async def upgrade_pilot(
        db: AsyncSession, 
        pilot: PilotModel, 
        request: PilotUpgradeRequest
    ) -> PilotModel:
        """
        Прокачивает характеристики пилота за XP в рамках асинхронной транзакции БД.
        
        :raises InsufficientXPError: Если у пилота недостаточно experience_points.
        :raises ValueError: Если достигнут лимит развития параметра.
        """
        if pilot.is_dead:
            raise ValueError("Погибший пилот (KIA) не может улучшать навыки.")
        
        if isinstance(request, SkillUpgrade):
            if request.upgrade_type == "gunnery":
                cost = GUNNERY_UPGRADE_COSTS.get(pilot.gunnery)
                if cost is None:
                    raise ValueError("Достигнут максимальный навык Gunnery (0)")
                if pilot.experience_points < cost:
                    raise InsufficientXPError(required=cost, available=pilot.experience_points)
                pilot.experience_points -= cost
                pilot.gunnery -= 1

            elif request.upgrade_type == "piloting":
                cost = PILOTING_UPGRADE_COSTS.get(pilot.piloting)
                if cost is None:
                    raise ValueError("Достигнут максимальный навык Piloting (1)")
                if pilot.experience_points < cost:
                    raise InsufficientXPError(required=cost, available=pilot.experience_points)
                pilot.experience_points -= cost
                pilot.piloting -= 1

        elif isinstance(request, EdgeUpgrade):
            cost = EDGE_UPGRADE_COSTS.get(pilot.edge_points)
            if cost is None:
                raise ValueError("Достигнуто максимальное значение Edge (10)")
            if pilot.experience_points < cost:
                raise InsufficientXPError(required=cost, available=pilot.experience_points)
            pilot.experience_points -= cost
            pilot.edge_points += 1

        elif isinstance(request, AbilityUpgrade):
            ability_name = request.ability_name.strip()
            if not ability_name:
                raise ValueError("Название способности не может быть пустым")

            current_abilities = list(getattr(pilot, "special_abilities", []) or [])
            if len(current_abilities) >= 5:
                raise ValueError("Достигнут лимит в 5 специальных способностей")

            if ability_name in current_abilities:
                raise ValueError("Эта способность уже изучена пилотом")

            ability_index = min(len(current_abilities), len(SPA_COST_TABLE) - 1)
            cost = SPA_COST_TABLE[ability_index]

            if pilot.experience_points < cost:
                raise InsufficientXPError(required=cost, available=pilot.experience_points)

            pilot.experience_points -= cost
            current_abilities.append(ability_name)
            pilot.special_abilities = current_abilities
            flag_modified(pilot, "special_abilities")

        db.add(pilot)
        await db.commit()
        await db.refresh(pilot)
        return pilot

    @staticmethod
    async def reset_progression(db: AsyncSession, pilot: PilotModel) -> PilotModel:
        """
        Сбрасывает всю прокачку пилота к стартовому состоянию и возвращает
        весь потраченный XP обратно в свободные очки опыта.
        """
        if pilot.is_dead:
            raise ValueError("Невозможно сбросить прокачку погибшего пилота")

        has_upgrades = (
            pilot.gunnery != pilot.base_gunnery
            or pilot.piloting != pilot.base_piloting
            or pilot.edge_points != pilot.base_edge_points
            or bool(pilot.special_abilities)
        )
        if not has_upgrades:
            raise ValueError("У пилота нет изученных улучшений для сброса")

        pilot.gunnery = pilot.base_gunnery
        pilot.piloting = pilot.base_piloting
        pilot.edge_points = pilot.base_edge_points
        pilot.special_abilities = []
        pilot.experience_points = pilot.total_xp_earned

        flag_modified(pilot, "special_abilities")
        db.add(pilot)
        await db.commit()
        await db.refresh(pilot)
        return pilot

    @classmethod
    async def heal_pilot(
        cls, db: AsyncSession, force: ForceModel, pilot_id: str, req: HealPilotRequest
    ) -> ForceModel:
        pilot = next((p for p in force.pilots if p.id == pilot_id), None)
        if not pilot:
            raise ValueError("Пилот не найден в составе отряда.")
        if pilot.is_dead:
            raise ValueError("Невозможно вылечить погибшего пилота.")
        if pilot.wounds <= 0:
            raise ValueError("У пилота нет активных ран.")
        if req.wounds_to_heal > pilot.wounds:
            raise ValueError(f"У пилота только {pilot.wounds} ран(ы).")
        if pilot.wounds_healed_this_month + req.wounds_to_heal > 2:
            raise ValueError(
                f"Превышен месячный лимит лечения (макс. 2 раны в месяц; уже вылечено: {pilot.wounds_healed_this_month})."
            )

        rate_per_wound = 10 if pilot.pilot_type == PilotType.BATTLE_ARMOR.value else 30
        base_cost = rate_per_wound * req.wounds_to_heal

        contract = await LogisticsService.get_active_contract(db, force.id)
        covered_sp, payable_sp = LogisticsService.apply_support_rights_coverage(base_cost, contract)
        from_ex, from_wc = LogisticsService.deduct_repair_sp(force, payable_sp)

        pilot.wounds -= req.wounds_to_heal
        pilot.wounds_healed_this_month += req.wounds_to_heal
        db.add_all([force, pilot])

        TrackLogService.record_event(
            db=db,
            force_id=force.id,
            contract_id=contract.id if contract else None,
            category=LogCategory.NON_COMBAT,
            event_type=LogEventType.PILOT_HEALED,
            title=f"Лечение пилота: {pilot.name}",
            description=(
                f"Вылечено ран: {req.wounds_to_heal} (осталось ран: {pilot.wounds}). "
                f"Стоимость: {base_cost} SP (наниматель: {covered_sp} SP, отряд: {payable_sp} SP)."
            ),
            sp_delta=-from_wc,
        )
        await db.commit()
        await db.refresh(force)
        return force

    @classmethod
    async def hire_pilot(cls, db: AsyncSession, force: ForceModel, req: HirePilotRequest) -> ForceModel:
        cost = cls.HIRE_COSTS[req.pilot_type]
        if force.support_points < cost:
            raise InsufficientSupportPointsError(required=cost, available=force.support_points)

        contract = await LogisticsService.get_active_contract(db, force.id)
        force.support_points -= cost

        base_edge = 1 if req.pilot_type == PilotType.NAMED_PILOT else 0
        new_pilot = PilotModel(
            force_id=force.id,
            name=req.name,
            pilot_type=req.pilot_type.value,
            gunnery=req.gunnery,
            piloting=req.piloting,
            edge_points=base_edge,
            base_gunnery=req.gunnery,
            base_piloting=req.piloting,
            base_edge_points=base_edge,
            experience_points=0,
            total_xp_earned=0,
            wounds=0,
            wounds_healed_this_month=0,
            is_dead=False,
        )
        db.add_all([force, new_pilot])

        TrackLogService.record_event(
            db=db,
            force_id=force.id,
            contract_id=contract.id if contract else None,
            category=LogCategory.NON_COMBAT,
            event_type=LogEventType.PILOT_HIRED,
            title=f"Найм персонала: {req.name}",
            description=f"Тип: {req.pilot_type.value} (G:{req.gunnery}/P:{req.piloting}). Стоимость найма: {cost} SP.",
            sp_delta=-cost,
        )
        await db.commit()
        await db.refresh(force)
        return force

    @classmethod
    async def dismiss_pilot(cls, db: AsyncSession, pilot: PilotModel) -> ForceModel:
        """FR-12: Отвязка и увольнение пилота из ростера отряда."""
        force_stmt = (
            select(ForceModel)
            .where(ForceModel.id == pilot.force_id)
            .options(selectinload(ForceModel.units), selectinload(ForceModel.pilots))
            .execution_options(populate_existing=True)
        )
        force = (await db.execute(force_stmt)).scalar_one()

        for unit in force.units:
            if unit.assigned_pilot_id == pilot.id:
                unit.assigned_pilot_id = None
                db.add(unit)

        contract_stmt = (
            select(SignedContractModel)
            .where(SignedContractModel.force_id == force.id, SignedContractModel.status == "ACTIVE")
            .order_by(SignedContractModel.signed_at.desc())
        )
        active_contract = (await db.execute(contract_stmt)).scalars().first()

        TrackLogService.record_event(
            db=db,
            force_id=force.id,
            contract_id=active_contract.id if active_contract else None,
            category=LogCategory.NON_COMBAT,
            event_type=LogEventType.PILOT_DISMISSED,
            title=f"Увольнение пилота: {pilot.name}",
            description=f"Пилот {pilot.name} ({pilot.pilot_type}) отвязан от техники и исключён из ростера отряда.",
            sp_delta=0,
            metadata={"pilot_id": pilot.id, "pilot_name": pilot.name, "pilot_type": pilot.pilot_type},
        )

        await db.delete(pilot)
        await db.commit()

        refreshed = (await db.execute(force_stmt)).scalar_one()
        return refreshed