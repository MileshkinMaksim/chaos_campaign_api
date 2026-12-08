from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import InsufficientSupportPointsError
from app.db.database import get_db
from app.db.models.force import ForceModel
from app.db.models.pilot import PilotModel
from app.dependencies.campaign import verify_force_ownership, verify_pilot_ownership
from app.schemas.force import ForceResponse
from app.schemas.pilot import (
    HealPilotRequest,
    HirePilotRequest,
    NamedPilot,
    PilotUpgradeRequest,
)
from app.services.pilot_service import PilotService

router = APIRouter()


@router.post("/{pilot_id}/heal", response_model=ForceResponse, summary="Лечение ран пилота (30 SP/рана, макс. 2/мес.)")
async def heal_pilot(
    pilot_id: str,
    payload: HealPilotRequest,
    force: ForceModel = Depends(verify_force_ownership),
    db: AsyncSession = Depends(get_db),
) -> ForceResponse:
    try:
        return await PilotService.heal_pilot(db=db, force=force, pilot_id=pilot_id, req=payload)
    except (ValueError, InsufficientSupportPointsError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/hire", response_model=ForceResponse, summary="Найм нового пилота (100/150/20 SP)")
async def hire_pilot(
    payload: HirePilotRequest,
    force: ForceModel = Depends(verify_force_ownership),
    db: AsyncSession = Depends(get_db),
) -> ForceResponse:
    try:
        return await PilotService.hire_pilot(db=db, force=force, req=payload)
    except (ValueError, InsufficientSupportPointsError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/{pilot_id}", response_model=NamedPilot, summary="Информация о пилоте")
async def get_pilot(
    pilot: PilotModel = Depends(verify_pilot_ownership),
):
    """Возвращает карточку пилота текущего пользователя."""
    return pilot


@router.post("/{pilot_id}/upgrade", response_model=NamedPilot, summary="Прокачка пилота за XP")
async def upgrade_pilot(
    request: PilotUpgradeRequest,
    pilot: PilotModel = Depends(verify_pilot_ownership),
    db: AsyncSession = Depends(get_db),
):
    """Транзакционно улучшает навык Gunnery/Piloting, добавляет Edge или покупает SPA за XP."""
    try:
        return await PilotService.upgrade_pilot(db=db, pilot=pilot, request=request)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e


@router.post(
    "/{pilot_id}/reset",
    response_model=NamedPilot,
    summary="Сброс всей прокачки пилота и возврат XP",
)
async def reset_pilot_progression(
    pilot: PilotModel = Depends(verify_pilot_ownership),
    db: AsyncSession = Depends(get_db),
):
    """Возвращает навыки Gunnery, Piloting, Edge и список SPA к стартовым значениям и восстанавливает XP."""
    try:
        return await PilotService.reset_progression(db=db, pilot=pilot)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e


@router.delete(
    "/{pilot_id}",
    response_model=ForceResponse,
    summary="Увольнение пилота из ростера отряда (FR-12)",
)
async def dismiss_pilot(
    pilot: PilotModel = Depends(verify_pilot_ownership),
    db: AsyncSession = Depends(get_db),
) -> ForceResponse:
    """Отвязывает пилота от меха и удаляет его из штата отряда."""
    try:
        return await PilotService.dismiss_pilot(db=db, pilot=pilot)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc