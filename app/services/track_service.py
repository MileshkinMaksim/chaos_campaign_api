import math
from typing import List
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import InsufficientSupportPointsError
from app.db.models.contract import SignedContractModel
from app.db.models.force import ForceModel
from app.db.models.pilot import PilotModel
from app.db.models.track_log import LogCategory, LogEventType
from app.schemas.force import UnitStatus
from app.schemas.track import (
    MVP_BONUS_XP,
    TrackCompletionRequest,
    TrackCompletionResponse,
    XPAllocationResult,
)
from app.services.log_service import TrackLogService


class TrackService:
    @staticmethod
    async def complete_track(
        db: AsyncSession,
        force: ForceModel,
        track_id: str,
        earned_sp: int,
        request: TrackCompletionRequest,
    ) -> TrackCompletionResponse:
        """
        Завершает трек в рамках единой ACID-транзакции:
        1. Проверяет достаточность SP (текущий баланс + earned_sp >= total_sp_spent_on_xp).
        2. Обновляет статусы мехов (DAMAGED, DESTROYED, TRULY_DESTROYED).
        3. Конвертирует SP пилотов в XP (1 SP = 1 XP, до 100/пилот, до 200/миссия) + MVP бонус.
        4. Фиксирует боевые события в TrackLogModel (FR-9).
        """
        total_sp_spent_on_xp = sum(p.sp_allocated_to_xp for p in request.pilot_performances)
        available_sp_after_reward = force.support_points + earned_sp

        if available_sp_after_reward < total_sp_spent_on_xp:
            raise InsufficientSupportPointsError(
                required=total_sp_spent_on_xp,
                available=available_sp_after_reward,
            )

        tx_ctx = db.begin_nested() if db.in_transaction() else db.begin()
        async with tx_ctx:
            # 1. Находим активный контракт отряда
            active_contract: SignedContractModel | None = None
            if request.contract_id:
                contract_stmt = select(SignedContractModel).where(
                    SignedContractModel.force_id == force.id,
                    SignedContractModel.status == "ACTIVE",
                    (SignedContractModel.id == request.contract_id)
                    | (SignedContractModel.s3_contract_id == request.contract_id),
                )
                active_contract = (await db.execute(contract_stmt)).scalars().first()
            if active_contract is None:
                fallback_stmt = (
                    select(SignedContractModel)
                    .where(
                        SignedContractModel.force_id == force.id,
                        SignedContractModel.status == "ACTIVE",
                    )
                    .order_by(SignedContractModel.signed_at.desc())
                )
                active_contract = (await db.execute(fallback_stmt)).scalars().first()

            terms = active_contract.terms_json if active_contract else {}
            support_type = terms.get("support_rights", "None")
            support_pct = int(terms.get("support_rights_percent", 0))
            battle_loss_compensation_total = 0

            # 2. Обновляем статусы мехов отряда
            outcome_map = {item.unit_id: item.status.value for item in request.unit_outcomes}
            
            units_by_id = {u.id: u for u in force.units}
            updated_units_count = 0
            for uid, new_status in outcome_map.items():
                unit = units_by_id.get(uid)
                if not unit:
                    continue
                prev_status = unit.status
                if prev_status != new_status:
                    updated_units_count += 1
                unit.status = new_status
                db.add(unit)

                if new_status == UnitStatus.TRULY_DESTROYED.value and prev_status != UnitStatus.TRULY_DESTROYED.value:
                    if support_type == "Battle" and support_pct > 0:
                        comp = math.floor(unit.bv2 * support_pct / 100)
                        battle_loss_compensation_total += comp

            net_sp_gained = earned_sp + battle_loss_compensation_total - total_sp_spent_on_xp
            force.support_points += net_sp_gained
            db.add(force)

            # 3. Конвертация SP в XP, обработка ран и гибели пилотов
            pilots_by_id = {p.id: p for p in force.pilots}
            xp_allocations: List[XPAllocationResult] = []
            resolved_contract_id = active_contract.id if active_contract else request.contract_id

            for perf in request.pilot_performances:
                pilot = pilots_by_id.get(perf.pilot_id)
                if not pilot:
                    continue

                if perf.wounds_taken > 0:
                    pilot.wounds = min(6, pilot.wounds + perf.wounds_taken)
                    if pilot.wounds >= 6:
                        pilot.is_dead = True
                    TrackLogService.record_event(
                        db=db,
                        force_id=force.id,
                        contract_id=resolved_contract_id,
                        track_id=track_id,
                        category=LogCategory.COMBAT,
                        event_type=LogEventType.PILOT_WOUNDED,
                        title=f"Ранение пилота: {pilot.name}",
                        description=f"Получено ран: {perf.wounds_taken} (всего ран: {pilot.wounds}/6).",
                    )

                if not perf.survived or pilot.is_dead:
                    pilot.is_dead = True
                    TrackLogService.record_event(
                        db=db,
                        force_id=force.id,
                        contract_id=resolved_contract_id,
                        track_id=track_id,
                        category=LogCategory.COMBAT,
                        event_type=LogEventType.PILOT_KIA,
                        title=f"Пилот погиб в бою (KIA): {pilot.name}",
                        description=f"Пилот {pilot.name} погиб при выполнении трека {track_id}.",
                    )
                    continue

                sp_xp = perf.sp_allocated_to_xp
                mvp_xp = MVP_BONUS_XP if perf.is_mvp else 0
                total_xp_gained = sp_xp + mvp_xp

                if total_xp_gained > 0:
                    pilot.experience_points += total_xp_gained
                    pilot.total_xp_earned += total_xp_gained

                db.add(pilot)
                xp_allocations.append(
                    XPAllocationResult(
                        pilot_id=pilot.id,
                        pilot_name=pilot.name,
                        sp_converted_xp=sp_xp,
                        mvp_bonus_xp=mvp_xp,
                        total_xp_gained=total_xp_gained,
                        new_total_xp=pilot.experience_points,
                    )
                )

            if active_contract:
                active_contract.tracks_completed += 1
                db.add(active_contract)

            resolved_contract_id = active_contract.id if active_contract else request.contract_id
            summary_text = (
                f"Трек {track_id} завершён: начислено {earned_sp} SP"
                + (f" (+{battle_loss_compensation_total} SP компенсация Battle)" if battle_loss_compensation_total else "")
                + f", конвертировано в XP {total_sp_spent_on_xp} SP (чистый прирост: {net_sp_gained:+d} SP), "
                f"обновлено мехов: {updated_units_count}."
            )
            TrackLogService.record_event(
                db=db,
                force_id=force.id,
                contract_id=resolved_contract_id,
                track_id=track_id,
                category=LogCategory.COMBAT,
                event_type=LogEventType.TRACK_COMPLETED,
                title=f"Итоги боевого трека: {track_id}",
                description=summary_text,
                sp_delta=net_sp_gained,
                metadata={
                    "earned_sp": earned_sp,
                    "battle_loss_compensation_sp": battle_loss_compensation_total,
                    "total_sp_spent_on_xp": total_sp_spent_on_xp,
                    "completed_objectives_ids": request.completed_objectives_ids,
                    "unit_status_updates": outcome_map,
                    "xp_allocations": [a.model_dump() for a in xp_allocations],
                },
            )

        await db.flush()

        return TrackCompletionResponse(
            track_id=track_id,
            sp_earned=earned_sp,
            total_sp_spent_on_xp=total_sp_spent_on_xp,
            net_sp_gained=net_sp_gained,
            new_force_sp=force.support_points,
            updated_units_count=updated_units_count,
            xp_allocations=xp_allocations,
            summary=summary_text,
        )