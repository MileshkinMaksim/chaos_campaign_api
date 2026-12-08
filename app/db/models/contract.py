import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from app.db.database import Base


class SignedContractModel(Base):
    """Подписанный отрядом контракт и прогресс его прохождения."""
    __tablename__ = "signed_contracts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    force_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("forces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    s3_contract_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    employer: Mapped[str] = mapped_column(String(150), nullable=False)
    location_hot_spot: Mapped[str] = mapped_column(String(100), nullable=False)
    primary_terrain: Mapped[str] = mapped_column(String(50), default="Wooded", nullable=False)
    action_type: Mapped[str] = mapped_column(String(50), nullable=False)
    briefing: Mapped[str] = mapped_column(Text, default="", nullable=False)

    length_months: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    months_paid: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    intensity_tracks: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    tracks_completed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    scale: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    transport_paid: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    terms_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    special_rules_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    status: Mapped[str] = mapped_column(String(20), default="ACTIVE", nullable=False, index=True)
    signed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    @property
    def terms(self) -> Dict[str, Any]:
        return self.terms_json

    @property
    def special_rules(self) -> Dict[str, Any]:
        return self.special_rules_json