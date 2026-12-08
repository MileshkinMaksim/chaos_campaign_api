from typing import List, Literal
from pydantic import BaseModel, Field
from app.schemas.force import Faction, WeightClass


class RepairRequest(BaseModel):
    """Запрос на ремонт поврежденной техники за SP."""
    unit_id: str = Field(..., description="ID поврежденного меха")

class RearmRequest(BaseModel):
    unit_id: str
    tons_standard: int = Field(default=0, ge=0)
    tons_advanced: int = Field(default=0, ge=0)
    is_alpha_strike: bool = False

class SalvageItemInput(BaseModel):
    chassis: str = Field(..., example="Griffin")
    model: str = Field(..., example="GRF-1N")
    tonnage: int = Field(..., ge=10, le=100, example=55)
    weight_class: WeightClass = Field(default=WeightClass.MEDIUM)
    bv2: int = Field(..., ge=50, le=6000, example=1272)
    is_clan_tech: bool = False
    action: Literal["SELL_FOR_SP", "BUY_TO_FORCE"] = Field(
        default="SELL_FOR_SP",
        description="SELL_FOR_SP = получить долю SP по контракту; BUY_TO_FORCE = выкупить юнит в ангар за BV2/2",
    )

class SalvageResolutionRequest(BaseModel):
    items: List[SalvageItemInput] = Field(..., min_length=1)


class RansomUnitRequest(BaseModel):
    chassis: str
    model: str
    tonnage: int = Field(..., ge=10, le=100)
    weight_class: WeightClass
    bv2: int = Field(..., ge=50, le=6000)
    is_clan_tech: bool = False

class PurchaseUnitRequest(BaseModel):
    """Запрос на покупку новой единицы техники."""
    chassis: str = Field(..., json_schema_extra={"example": "Catapult"})
    model: str = Field(..., json_schema_extra={"example": "CPLT-C1"})
    tonnage: int = Field(..., ge=20, le=100, json_schema_extra={"example": 65})
    weight_class: WeightClass = Field(..., json_schema_extra={"example": WeightClass.HEAVY})
    bv2: int = Field(..., ge=100, le=5000, json_schema_extra={"example": 1399})
    cost_sp: int = Field(..., ge=0, json_schema_extra={"example": 300})

class ScrapUnitRequest(BaseModel):
    """Запрос на списание, продажу или утилизацию техники."""
    unit_id: str = Field(..., description="ID списываемого меха")