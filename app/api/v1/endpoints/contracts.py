import math

from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ReputationRequirementNotMetError
from app.db.database import get_db
from app.db.models.contract import SignedContractModel
from app.db.models.force import ForceModel
from app.db.models.track_log import LogCategory, LogEventType
from app.dependencies.campaign import verify_force_ownership
from app.schemas.contract import (
    ContractNegotiationOffer,
    ContractResponse,
    ContractSignRequest,
    PayTransportRequest,
    SignedContractResponse,
    CompleteContractRequest,
)
from app.services.log_service import TrackLogService
from app.services.negotiation_engine import NegotiationEngine
from app.services.s3_contract_storage import s3_contract_storage

router = APIRouter()


@router.get("/available", response_model=List[ContractResponse], summary="Доступные контракты из S3")
async def get_available_contracts(
    force_id: Optional[str] = Query(None, description="ID отряда для исключения уже пройденных контрактов"),
    employer: Optional[str] = Query(None, description="Фракция или наниматель"),
    location_hot_spot: Optional[str] = Query(None, description="Локация Hot Spot"),
    tag: Optional[str] = Query(None, description="Тег контракта"),
    db: AsyncSession = Depends(get_db),
) -> List[ContractResponse]:
    contracts = s3_contract_storage.list_available_contracts(
        employer=employer,
        location_hot_spot=location_hot_spot,
        tag=tag,
    )
    if force_id:
        stmt = select(SignedContractModel.s3_contract_id).where(
            SignedContractModel.force_id == force_id,
            SignedContractModel.status.in_(["ACTIVE", "COMPLETED"]),
        )
        taken_ids = set((await db.execute(stmt)).scalars().all())
        contracts = [c for c in contracts if c.id not in taken_ids]
    return contracts

@router.get("/active", response_model=Optional[SignedContractResponse], summary="Текущий активный контракт отряда")
async def get_active_contract(
    force: ForceModel = Depends(verify_force_ownership),
    db: AsyncSession = Depends(get_db),
) -> Optional[SignedContractResponse]:
    stmt = (
        select(SignedContractModel)
        .where(SignedContractModel.force_id == force.id, SignedContractModel.status == "ACTIVE")
        .order_by(SignedContractModel.signed_at.desc())
    )
    res = await db.execute(stmt)
    active = res.scalars().first()
    return SignedContractResponse.model_validate(active) if active else None


@router.get("/history", response_model=List[SignedContractResponse], summary="История контрактов отряда")
async def get_contract_history(
    force: ForceModel = Depends(verify_force_ownership),
    db: AsyncSession = Depends(get_db),
) -> List[SignedContractResponse]:
    stmt = (
        select(SignedContractModel)
        .where(SignedContractModel.force_id == force.id)
        .order_by(SignedContractModel.signed_at.desc())
    )
    res = await db.execute(stmt)
    return [SignedContractResponse.model_validate(c) for c in res.scalars().all()]


@router.post("/{contract_id}/negotiate", response_model=ContractResponse, summary="Переговоры по контракту")
async def negotiate_contract(
    contract_id: str,
    offer: ContractNegotiationOffer,
    force: ForceModel = Depends(verify_force_ownership),
    db: AsyncSession = Depends(get_db),
) -> ContractResponse:
    contract = s3_contract_storage.get_contract_by_id(contract_id)
    if not contract:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Контракт '{contract_id}' не найден в каталоге S3",
        )

    try:
        negotiated_contract = NegotiationEngine.validate_negotiation_offer(
            force=force,
            contract=contract,
            requested_terms=offer.requested_terms,
            scale=offer.scale,
        )
    except ReputationRequirementNotMetError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": "ReputationRequirementNotMetError",
                "message": exc.message,
                "required_reputation": exc.required,
                "current_reputation": exc.current,
            },
        ) from exc

    TrackLogService.record_event(
        db=db,
        force_id=force.id,
        contract_id=contract.id,
        category=LogCategory.NON_COMBAT,
        event_type=LogEventType.CONTRACT_NEGOTIATED,
        title=f"Переговоры по контракту: {contract.title}",
        description=(
            f"Условия согласованы (Scale {offer.scale}, репутация {force.reputation_score}). "
            f"Base Pay: {offer.requested_terms.base_payment_percent}%, "
            f"Command: {offer.requested_terms.command_rights.value}, "
            f"Salvage: {offer.requested_terms.salvage_rights.value} ({offer.requested_terms.salvage_rights_percent}%)."
        ),
        metadata={
            "location_hot_spot": contract.location_hot_spot,
            "scale": offer.scale,
            "requested_terms": offer.requested_terms.model_dump(mode="json"),
        },
    )
    await db.flush()
    return negotiated_contract

@router.post(
    "/signed/{signed_contract_id}/pay-transport",
    response_model=SignedContractResponse,
    summary="Оплата перелёта по Scale (250×Scale SP) с учётом покрытия транспорта",
)
async def pay_contract_transport(
    signed_contract_id: str,
    payload: PayTransportRequest,
    force: ForceModel = Depends(verify_force_ownership),
    db: AsyncSession = Depends(get_db),
) -> SignedContractResponse:
    stmt = select(SignedContractModel).where(
        SignedContractModel.id == signed_contract_id,
        SignedContractModel.force_id == force.id,
    )
    signed = (await db.execute(stmt)).scalar_one_or_none()
    if not signed or signed.status != "ACTIVE":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Активный контракт не найден.")
    if signed.transport_paid:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Перелёт по этому контракту уже оплачен.")

    multiplier = 2 if payload.round_trip else 1
    total_transport_sp = 250 * signed.scale * multiplier
    coverage_pct = int((signed.terms_json or {}).get("transport_coverage_percent", 0))
    covered_sp = math.floor(total_transport_sp * coverage_pct / 100)
    player_pays_sp = max(0, total_transport_sp - covered_sp)

    if force.support_points < player_pays_sp:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Недостаточно SP для оплаты перелёта: требуется {player_pays_sp} SP, доступно {force.support_points} SP.",
        )

    force.support_points -= player_pays_sp
    signed.transport_paid = True
    db.add_all([force, signed])

    TrackLogService.record_event(
        db=db,
        force_id=force.id,
        contract_id=signed.id,
        category=LogCategory.NON_COMBAT,
        event_type=LogEventType.TRANSPORT_PAID,
        title=f"Оплата перелёта (Scale {signed.scale})",
        description=(
            f"Полная стоимость ({'туда-обратно' if payload.round_trip else 'в одну сторону'}): {total_transport_sp} SP. "
            f"Покрытие нанимателя ({coverage_pct}%): {covered_sp} SP. Оплачено отрядом: {player_pays_sp} SP."
        ),
        sp_delta=-player_pays_sp,
    )
    await db.commit()
    await db.refresh(signed)
    return SignedContractResponse.model_validate(signed)


@router.post(
    "/signed/{signed_contract_id}/collect-monthly-pay",
    response_model=SignedContractResponse,
    summary="Начать новый месяц: начисление Base Pay и списание обслуживания отряда (500 * Scale)",
)
async def collect_monthly_base_pay(
    signed_contract_id: str,
    force: ForceModel = Depends(verify_force_ownership),
    db: AsyncSession = Depends(get_db),
) -> SignedContractResponse:
    stmt = select(SignedContractModel).where(
        SignedContractModel.id == signed_contract_id,
        SignedContractModel.force_id == force.id,
    )
    signed = (await db.execute(stmt)).scalar_one_or_none()
    if not signed or signed.status != "ACTIVE":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Активный контракт не найден.")
    if signed.months_paid >= signed.length_months:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Все {signed.length_months} мес. контракта уже закрыты.",
        )

    base_pay_pct = int((signed.terms_json or {}).get("base_payment_percent", 100))
    scale_base = 500 * signed.scale
    monthly_payout = round(scale_base * base_pay_pct / 100)
    upkeep_cost = 500 * signed.scale
    net_delta = monthly_payout - upkeep_cost

    if force.support_points + net_delta < 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Недостаточно SP для оплаты обслуживания отряда ({upkeep_cost} SP) с учётом выплаты "
                f"Base Pay ({monthly_payout} SP). Не хватает {abs(force.support_points + net_delta)} SP."
            ),
        )

    force.support_points += net_delta
    expired_exchange_sp = force.restricted_repair_sp
    force.restricted_repair_sp = 0  # Неиспользованные Exchange SP сгорают в конце месяца
    signed.months_paid += 1

    # Сброс месячного лимита лечения ран пилотов (2 раны/мес.)
    for pilot in force.pilots:
        pilot.wounds_healed_this_month = 0
        db.add(pilot)

    db.add_all([force, signed])

    sign_str = "+" if net_delta >= 0 else ""
    TrackLogService.record_event(
        db=db,
        force_id=force.id,
        contract_id=signed.id,
        category=LogCategory.NON_COMBAT,
        event_type=LogEventType.MONTHLY_BASE_PAY,
        title=f"Новый месяц ({signed.months_paid}/{signed.length_months}): {sign_str}{net_delta} SP",
        description=(
            f"Base Pay (Scale {signed.scale}, {base_pay_pct}%): +{monthly_payout} SP. "
            f"Обслуживание отряда (500 × Scale {signed.scale}): -{upkeep_cost} SP. "
            f"Итоговое изменение счёта: {sign_str}{net_delta} SP."
            + (f" Сгорело неиспользованных Exchange SP: {expired_exchange_sp}." if expired_exchange_sp > 0 else "")
        ),
        sp_delta=net_delta,
    )
    await db.commit()
    await db.refresh(signed)
    return SignedContractResponse.model_validate(signed)


# 2. Разрыв контракта в любой момент (-3 репутации)
@router.post(
    "/signed/{signed_contract_id}/breach",
    response_model=SignedContractResponse,
    summary="Разорвать активный контракт (-3 репутации)",
)
async def breach_contract(
    signed_contract_id: str,
    force: ForceModel = Depends(verify_force_ownership),
    db: AsyncSession = Depends(get_db),
) -> SignedContractResponse:
    stmt = select(SignedContractModel).where(
        SignedContractModel.id == signed_contract_id,
        SignedContractModel.force_id == force.id,
    )
    signed = (await db.execute(stmt)).scalar_one_or_none()
    if not signed or signed.status != "ACTIVE":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Активный контракт не найден.")

    signed.status = "BREACHED"
    force.reputation_score -= 3
    force.restricted_repair_sp = 0
    db.add_all([force, signed])

    TrackLogService.record_event(
        db=db,
        force_id=force.id,
        contract_id=signed.id,
        category=LogCategory.NON_COMBAT,
        event_type=LogEventType.REPUTATION_CHANGED,
        reputation_delta=-3,  
        title=f"Контракт разорван: {signed.title} (-3 репутации)",
        description=(
            f"Отряд в одностороннем порядке разорвал контракт «{signed.title}» "
            f"(пройдено треков: {signed.tracks_completed}/{signed.intensity_tracks}). "
            f"Штраф к репутации: -3 (текущая репутация: {force.reputation_score})."
        ),
        sp_delta=0,
    )
    await db.commit()
    await db.refresh(signed)
    return SignedContractResponse.model_validate(signed)


# 3. Завершение контракта после прохождения всех треков (Победа: +1 репутации, Поражение: 0)
@router.post(
    "/signed/{signed_contract_id}/complete",
    response_model=SignedContractResponse,
    summary="Закончить контракт после прохождения всех треков (Победа: +1 репутации, Поражение: 0)",
)
async def complete_contract(
    signed_contract_id: str,
    payload: CompleteContractRequest,
    force: ForceModel = Depends(verify_force_ownership),
    db: AsyncSession = Depends(get_db),
) -> SignedContractResponse:
    stmt = select(SignedContractModel).where(
        SignedContractModel.id == signed_contract_id,
        SignedContractModel.force_id == force.id,
    )
    signed = (await db.execute(stmt)).scalar_one_or_none()
    if not signed or signed.status != "ACTIVE":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Активный контракт не найден.")

    if signed.tracks_completed < signed.intensity_tracks:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Нельзя завершить контракт до прохождения всех треков "
                f"({signed.tracks_completed}/{signed.intensity_tracks})."
            ),
        )

    is_victory = payload.outcome == "VICTORY"
    rep_delta = 1 if is_victory else 0

    signed.status = "COMPLETED" if is_victory else "FAILED"
    force.reputation_score += rep_delta
    force.restricted_repair_sp = 0
    db.add_all([force, signed])

    outcome_label = "Победа" if is_victory else "Поражение"
    rep_label = "+1 к репутации" if is_victory else "без изменения репутации"

    TrackLogService.record_event(
        db=db,
        force_id=force.id,
        contract_id=signed.id,
        category=LogCategory.NON_COMBAT,
        event_type=LogEventType.CONTRACT_COMPLETED,
        title=f"Контракт завершён ({outcome_label}): {signed.title}",
        description=(
            f"Все треки контракта пройдены ({signed.tracks_completed}/{signed.intensity_tracks}). "
            f"Итог кампании: {outcome_label} ({rep_label}; текущая репутация: {force.reputation_score})."
        ),
        sp_delta=0,
    )
    await db.commit()
    await db.refresh(signed)
    return SignedContractResponse.model_validate(signed)

@router.post("/{contract_id}/sign", response_model=SignedContractResponse, summary="Подписание контракта отрядом")
async def sign_contract(
    contract_id: str,
    payload: Optional[ContractSignRequest] = None,
    force: ForceModel = Depends(verify_force_ownership),
    db: AsyncSession = Depends(get_db),
) -> SignedContractResponse:
    active_stmt = select(SignedContractModel).where(
        SignedContractModel.force_id == force.id,
        SignedContractModel.status == "ACTIVE",
    )
    if (await db.execute(active_stmt)).scalars().first() is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="У отряда уже есть активный контракт. Завершите его перед подписанием нового.",
        )

    contract = s3_contract_storage.get_contract_by_id(contract_id)
    if not contract:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Контракт '{contract_id}' не найден в каталоге S3",
        )

    req = payload or ContractSignRequest()
    final_terms = contract.terms
    if req.negotiated_terms is not None:
        try:
            validated = NegotiationEngine.validate_negotiation_offer(
                force=force,
                contract=contract,
                requested_terms=req.negotiated_terms,
                scale=req.scale,
            )
            final_terms = validated.terms
        except ReputationRequirementNotMetError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=exc.message) from exc

    signed = SignedContractModel(
        force_id=force.id,
        s3_contract_id=contract.id,
        title=contract.title,
        briefing=contract.briefing,
        employer=contract.employer,
        location_hot_spot=contract.location_hot_spot,
        primary_terrain=contract.primary_terrain,
        action_type=contract.action_type.value,
        length_months=contract.length_months,
        intensity_tracks=contract.intensity_tracks,
        tracks_completed=0,
        scale=req.scale,
        terms_json=final_terms.model_dump(mode="json"),
        special_rules_json=contract.special_rules,
        status="ACTIVE",
    )
    db.add(signed)
    await db.flush()

    TrackLogService.record_event(
        db=db,
        force_id=force.id,
        contract_id=signed.id,
        category=LogCategory.NON_COMBAT,
        event_type=LogEventType.CONTRACT_SIGNED,
        title=f"Подписан контракт: {signed.title}",
        description=(
            f"Наниматель: {signed.employer} ({signed.location_hot_spot}). "
            f"Scale {signed.scale}, длительность {signed.length_months} мес., треков: {signed.intensity_tracks}."
        ),
        metadata={"s3_contract_id": contract.id, "terms": final_terms.model_dump(mode="json")},
    )
    await db.commit()
    await db.refresh(signed)
    return SignedContractResponse.model_validate(signed)


