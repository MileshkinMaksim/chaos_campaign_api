from typing import Any, Dict, List, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.models.track_log import LogCategory, LogEventType, TrackLogModel


class TrackLogService:
    @staticmethod
    def record_event(
        db: AsyncSession,
        force_id: str,
        category: LogCategory,
        event_type: LogEventType,
        title: str,
        description: str,
        contract_id: Optional[str] = None,
        track_id: Optional[str] = None,
        sp_delta: int = 0,
        reputation_delta: int = 0,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> TrackLogModel:
        """Добавляет событие в текущую SQLAlchemy-сессию (коммитится вместе с основной транзакцией)."""
        log_entry = TrackLogModel(
            force_id=force_id,
            contract_id=contract_id,
            track_id=track_id,
            category=category.value,
            event_type=event_type.value,
            title=title,
            description=description,
            sp_delta=sp_delta,
            reputation_delta=reputation_delta,
            metadata_json=metadata or {},
        )
        db.add(log_entry)
        return log_entry

    @staticmethod
    async def get_force_chronicle(
        db: AsyncSession,
        force_id: str,
        category: Optional[LogCategory] = None,
        contract_id: Optional[str] = None,
        track_id: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[TrackLogModel]:
        """Возвращает хронологическую ленту событий отряда."""
        stmt = select(TrackLogModel).where(TrackLogModel.force_id == force_id)

        if category is not None:
            stmt = stmt.where(TrackLogModel.category == category.value)
        if contract_id is not None:
            stmt = stmt.where(TrackLogModel.contract_id == contract_id)
        if track_id is not None:
            stmt = stmt.where(TrackLogModel.track_id == track_id)

        stmt = stmt.order_by(TrackLogModel.created_at.asc()).offset(offset).limit(limit)
        result = await db.execute(stmt)
        return list(result.scalars().all())