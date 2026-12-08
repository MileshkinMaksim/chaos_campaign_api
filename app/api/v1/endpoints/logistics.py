from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import InsufficientSupportPointsError
from app.db.database import get_db
from app.db.models.force import ForceModel
from app.dependencies.campaign import verify_force_ownership
from app.schemas.force import ForceResponse
from app.schemas.logistics import (
    RansomUnitRequest,
    RearmRequest,
    RepairRequest,
    SalvageResolutionRequest,
    ScrapUnitRequest,
)
from app.services.logistics_service import LogisticsService

router = APIRouter()


@router.post("/repair", response_model=ForceResponse)
async def repair_unit(payload: RepairRequest, force: ForceModel = Depends(verify_force_ownership), db: AsyncSession = Depends(get_db)) -> ForceResponse:
    try:
        return await LogisticsService.repair_unit(db=db, force=force, unit_id=payload.unit_id)
    except (ValueError, InsufficientSupportPointsError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/rearm", response_model=ForceResponse)
async def rearm_unit(payload: RearmRequest, force: ForceModel = Depends(verify_force_ownership), db: AsyncSession = Depends(get_db)) -> ForceResponse:
    try:
        return await LogisticsService.rearm_unit(db=db, force=force, req=payload)
    except (ValueError, InsufficientSupportPointsError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/salvage", response_model=ForceResponse)
async def resolve_salvage(payload: SalvageResolutionRequest, force: ForceModel = Depends(verify_force_ownership), db: AsyncSession = Depends(get_db)) -> ForceResponse:
    try:
        return await LogisticsService.resolve_salvage(db=db, force=force, req=payload)
    except (ValueError, InsufficientSupportPointsError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/ransom", response_model=ForceResponse)
async def ransom_unit(payload: RansomUnitRequest, force: ForceModel = Depends(verify_force_ownership), db: AsyncSession = Depends(get_db)) -> ForceResponse:
    try:
        return await LogisticsService.ransom_own_unit(db=db, force=force, req=payload)
    except (ValueError, InsufficientSupportPointsError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/scrap", response_model=ForceResponse, summary="Продажа или утилизация техники (FR-12)")
async def scrap_unit(
    payload: ScrapUnitRequest,
    force: ForceModel = Depends(verify_force_ownership),
    db: AsyncSession = Depends(get_db),
) -> ForceResponse:
    try:
        return await LogisticsService.scrap_unit(db=db, force=force, unit_id=payload.unit_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc