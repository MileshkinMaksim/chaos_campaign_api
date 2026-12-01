from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Literal
from pydantic import BaseModel, ConfigDict, Field


class CommandRights(str, Enum):
    INTEGRATED = "Integrated"
    HOUSE = "House"
    LIAISON = "Liaison"
    INDEPENDENT = "Independent"


class SalvageRights(str, Enum):
    NONE = "None"
    EXCHANGE = "Exchange"
    PERCENT = "Percent"
    FULL = "Full"


class SupportRights(str, Enum):
    NONE = "None"
    STRAIGHT = "Straight"
    BATTLE = "Battle"


class ContractActionType(str, Enum):
    RAID = "Raid"
    PIRATE_RAID = "Pirate Raid"
    EXPEDITION = "Expedition"
    PIRATE_HUNT = "Pirate Hunt"
    GUERRILLA_OPERATIONS = "Guerrilla Operations"
    GARRISON = "Garrison"
    CADRE_DUTY = "Cadre Duty"
    INVASION = "Invasion"
    RETAINER = "Retainer"


class ContractTerms(BaseModel):
    base_payment_percent: int = Field(default=100, ge=0, json_schema_extra={"example": 100})
    command_rights: CommandRights = Field(default=CommandRights.INDEPENDENT)
    salvage_rights: SalvageRights = Field(default=SalvageRights.PERCENT)
    salvage_rights_percent: int = Field(default=40, ge=0, le=100)
    support_rights: SupportRights = Field(default=SupportRights.STRAIGHT)
    support_rights_percent: int = Field(default=80, ge=0, le=100)
    transport_coverage_percent: int = Field(default=100, ge=0, le=100)

    base_pay_step: Optional[int] = Field(default=7, ge=1, le=17)
    command_rights_step: Optional[int] = Field(default=11, ge=1, le=17)
    salvage_rights_step: Optional[int] = Field(default=7, ge=1, le=17)
    support_rights_step: Optional[int] = Field(default=6, ge=1, le=17)
    transport_step: Optional[int] = Field(default=9, ge=1, le=17)

    model_config = ConfigDict(from_attributes=True)


class ContractNegotiationOffer(BaseModel):
    """Запрос на согласование условий контракта."""
    force_id: Optional[str] = Field(None, description="ID отряда")
    scale: int = Field(default=1, ge=1, le=3, description="Масштаб контракта (Contract Scale)")
    requested_terms: ContractTerms


class ContractSignRequest(BaseModel):
    """Запрос на подписание контракта отрядом."""
    scale: int = Field(default=1, ge=1, le=3, description="Выбранный масштаб контракта (Scale 1–3)")
    negotiated_terms: Optional[ContractTerms] = Field(
        None, description="Согласованные на переговорах условия (если не переданы — берутся базовые)"
    )


class ContractResponse(BaseModel):
    """Полная карточка шаблона контракта из S3."""
    id: str
    title: str
    employer: str
    location_hot_spot: str
    primary_terrain: str = "Wooded"
    action_type: ContractActionType = ContractActionType.RAID
    length_months: int = 3
    intensity_tracks: int = 3
    tags: List[str] = Field(default_factory=list)
    briefing: str = ""
    terms: ContractTerms
    negotiation_rules: Dict[str, Any] = Field(default_factory=dict)
    special_rules: Dict[str, Any] = Field(default_factory=dict)
    is_signed: bool = False
    is_completed: bool = False

    model_config = ConfigDict(from_attributes=True)


class SignedContractResponse(BaseModel):
    """Активный или завершённый контракт отряда в PostgreSQL/SQLite."""
    id: str
    force_id: str
    s3_contract_id: str
    title: str
    employer: str
    location_hot_spot: str
    primary_terrain: str
    action_type: str
    briefing: str = ""
    length_months: int
    months_paid: int = 0
    intensity_tracks: int
    tracks_completed: int
    scale: int
    transport_paid: bool = False
    terms: ContractTerms
    special_rules: Dict[str, Any] = Field(default_factory=dict)
    status: str
    signed_at: datetime
    completed_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

class PayTransportRequest(BaseModel):
    round_trip: bool = Field(default=False, description="False = 1 перелёт (250×Scale), True = туда и обратно (500×Scale)")

class CompleteContractRequest(BaseModel):
    outcome: Literal["VICTORY", "DEFEAT"]