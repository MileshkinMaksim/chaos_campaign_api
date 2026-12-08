import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, Optional
from sqlalchemy import DateTime, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from app.db.database import Base


class LogCategory(str, Enum):
    COMBAT = "COMBAT"
    NON_COMBAT = "NON_COMBAT"


class LogEventType(str, Enum):
    CONTRACT_NEGOTIATED = "CONTRACT_NEGOTIATED"
    CONTRACT_SIGNED = "CONTRACT_SIGNED"
    CONTRACT_COMPLETED = "CONTRACT_COMPLETED"
    MONTHLY_BASE_PAY = "MONTHLY_BASE_PAY"
    TRANSPORT_PAID = "TRANSPORT_PAID"
    TRACK_STARTED = "TRACK_STARTED"
    TRACK_COMPLETED = "TRACK_COMPLETED"
    SP_CONVERTED_TO_XP = "SP_CONVERTED_TO_XP"
    UNIT_STATUS_CHANGED = "UNIT_STATUS_CHANGED"
    REPAIR_EXECUTED = "REPAIR_EXECUTED"
    UNIT_SCRAPPED = "UNIT_SCRAPPED"
    SALVAGE_PROCESSED = "SALVAGE_PROCESSED"
    PILOT_HEALED = "PILOT_HEALED"
    PILOT_HIRED = "PILOT_HIRED"
    PILOT_DISMISSED = "PILOT_DISMISSED"
    PILOT_WOUNDED = "PILOT_WOUNDED"
    PILOT_KIA = "PILOT_KIA"
    REPUTATION_CHANGED = "REPUTATION_CHANGED"


class TrackLogModel(Base):
    """Хронологическая запись боевых и небоевых событий контракта и миссий."""
    __tablename__ = "track_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    force_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("forces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    contract_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    track_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)

    category: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)

    sp_delta: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reputation_delta: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    metadata_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )