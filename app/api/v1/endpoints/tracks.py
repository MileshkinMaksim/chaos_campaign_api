from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import InsufficientSupportPointsError
from app.db.database import get_db
from app.db.models.force import ForceModel
from app.db.models.track_log import LogCategory
from app.dependencies.campaign import verify_force_ownership
from app.schemas.track import TrackCompletionRequest, TrackCompletionResponse
from app.schemas.track_log import TrackLogResponse
from app.services.log_service import TrackLogService
from app.services.track_service import TrackService

router = APIRouter()


@router.get(
    "/logs",
    response_model=List[TrackLogResponse],
    summary="Чтение хронологии боевых и небоевых событий отряда",
)
async def read_track_logs(
    category: Optional[LogCategory] = Query(None, description="Фильтр: COMBAT или NON_COMBAT"),
    contract_id: Optional[str] = Query(None, description="Фильтр по ID контракта"),
    track_id: Optional[str] = Query(None, description="Фильтр по ID трека"),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    force: ForceModel = Depends(verify_force_ownership),
    db: AsyncSession = Depends(get_db),
) -> List[TrackLogResponse]:
    logs = await TrackLogService.get_force_chronicle(
        db=db,
        force_id=force.id,
        category=category,
        contract_id=contract_id,
        track_id=track_id,
        limit=limit,
        offset=offset,
    )
    return [TrackLogResponse.model_validate(item) for item in logs]


@router.post(
    "/{track_id}/complete",
    response_model=TrackCompletionResponse,
    summary="ACID-фиксация итогов миссии и конвертация SP в XP",
)
async def complete_track(
    track_id: str,
    request: TrackCompletionRequest,
    earned_sp: int = Query(500, ge=0, description="Базовая боевая выплата за трек (Combat Pay)"),
    force: ForceModel = Depends(verify_force_ownership),
    db: AsyncSession = Depends(get_db),
) -> TrackCompletionResponse:
    try:
        result = await TrackService.complete_track(
            db=db,
            force=force,
            track_id=track_id,
            earned_sp=earned_sp,
            request=request,
        )
        await db.commit()
        return result
    except InsufficientSupportPointsError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": "InsufficientSupportPointsError",
                "message": exc.message,
                "required_sp": exc.required,
                "available_sp": exc.available,
            },
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc