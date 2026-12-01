import enum
import uuid
from typing import TYPE_CHECKING, List, Optional
from sqlalchemy import Boolean, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.database import Base

if TYPE_CHECKING:
    from app.db.models.user import UserModel


class UnitStatus(str, enum.Enum):
    OPERATIONAL = "Operational"
    ARMOR_DAMAGE = "Armor damage"
    STRUCTURE_DAMAGE = "Structure damage"
    CRIPPLED = "Crippled"
    DESTROYED = "Destroyed"
    TRULY_DESTROYED = "Truly destroyed"


class WeightClass(str, enum.Enum):
    LIGHT = "Light"
    MEDIUM = "Medium"
    HEAVY = "Heavy"
    ASSAULT = "Assault"


class ForceModel(Base):
    __tablename__ = "forces"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    owner_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    sponsoring_faction: Mapped[str] = mapped_column(String(50), nullable=False)
    support_points: Mapped[int] = mapped_column(Integer, default=3000, nullable=False)
    restricted_repair_sp: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reputation_score: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    owner: Mapped["UserModel"] = relationship("UserModel", back_populates="forces")
    units: Mapped[List["MechUnitModel"]] = relationship(
        "MechUnitModel", back_populates="force", cascade="all, delete-orphan"
    )
    pilots: Mapped[List["PilotModel"]] = relationship(
        "PilotModel", back_populates="force", cascade="all, delete-orphan"
    )


class MechUnitModel(Base):
    __tablename__ = "mech_units"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    force_id: Mapped[str] = mapped_column(String(36), ForeignKey("forces.id", ondelete="CASCADE"), nullable=False, index=True)
    chassis: Mapped[str] = mapped_column(String(100), nullable=False)
    model: Mapped[str] = mapped_column(String(50), nullable=False)
    tonnage: Mapped[int] = mapped_column(Integer, nullable=False)
    weight_class: Mapped[str] = mapped_column(String(20), nullable=False)
    bv2: Mapped[int] = mapped_column(Integer, nullable=False)
    is_clan_tech: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default=UnitStatus.OPERATIONAL.value, nullable=False)
    assigned_pilot_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("pilots.id", ondelete="SET NULL"), nullable=True
    )

    force: Mapped["ForceModel"] = relationship("ForceModel", back_populates="units")