from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import InsufficientSupportPointsError
from app.db.database import get_db
from app.db.models.force import ForceModel
from app.db.models.pilot import PilotModel
from app.db.models.user import UserModel
from app.dependencies.auth import get_current_user
from app.dependencies.campaign import verify_force_ownership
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
    pilot_id: str = Path(..., description="UUID пилота"),
    db: AsyncSession = Depends(get_db),
    current_user: UserModel = Depends(get_current_user)
):
    """Возвращает карточку пилота из СУБД."""
    stmt = select(PilotModel).where(PilotModel.id == pilot_id)
    res = await db.execute(stmt)
    pilot = res.scalar_one_or_none()
    if not pilot:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Пилот не найден")
    return pilot


@router.post("/{pilot_id}/upgrade", response_model=NamedPilot, summary="Прокачка пилота за XP")
async def upgrade_pilot(
    request: PilotUpgradeRequest,
    pilot_id: str = Path(..., description="UUID пилота"),
    db: AsyncSession = Depends(get_db),
    current_user: UserModel = Depends(get_current_user)
):
    """
    Транзакционно улучшает навык Gunnery/Piloting, добавляет Edge или покупает SPA за XP.
    
    * **400 Bad Request**: Недостаточно XP (`InsufficientXPError`) или достигнут предел.
    """
    stmt = select(PilotModel).where(PilotModel.id == pilot_id)
    res = await db.execute(stmt)
    pilot = res.scalar_one_or_none()
    if not pilot:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Пилот не найден")

    try:
        return await PilotService.upgrade_pilot(db=db, pilot=pilot, request=request)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.post(
    "/{pilot_id}/reset",
    response_model=NamedPilot,
    summary="Сброс всей прокачки пилота и возврат XP",
)
async def reset_pilot_progression(
    pilot_id: str = Path(..., description="UUID пилота"),
    db: AsyncSession = Depends(get_db),
    current_user: UserModel = Depends(get_current_user),
):
    """
    Возвращает навыки Gunnery, Piloting, Edge и список SPA к стартовым значениям
    и восстанавливает доступный XP до total_xp_earned.
    """
    stmt = (
        select(PilotModel)
        .join(ForceModel, PilotModel.force_id == ForceModel.id)
        .where(PilotModel.id == pilot_id, ForceModel.owner_id == current_user.id)
    )
    res = await db.execute(stmt)
    pilot = res.scalar_one_or_none()
    if not pilot:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Пилот не найден или доступ запрещён",
        )

    try:
        return await PilotService.reset_progression(db=db, pilot=pilot)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))