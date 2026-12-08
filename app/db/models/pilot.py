import uuid
from typing import List, Optional
from sqlalchemy import Boolean, ForeignKey, Integer, JSON, String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.database import Base


class PilotModel(Base):
    __tablename__ = "pilots"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    force_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("forces.id", ondelete="CASCADE"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    pilot_type: Mapped[str] = mapped_column(String(30), default="NAMED_PILOT", nullable=False)  # NAMED_PILOT | MECHWARRIOR | BATTLE_ARMOR
    gunnery: Mapped[int] = mapped_column(Integer, default=4, nullable=False)
    piloting: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    edge_points: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    base_gunnery: Mapped[int] = mapped_column(Integer, default=4, nullable=False)
    base_piloting: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    base_edge_points: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    experience_points: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_xp_earned: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    special_abilities: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)

    wounds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    wounds_healed_this_month: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_dead: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_temporary_hire: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    force: Mapped[Optional["ForceModel"]] = relationship("ForceModel", back_populates="pilots")