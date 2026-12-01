from typing import Dict, List, Optional
from pydantic import BaseModel, Field, model_validator
from app.schemas.force import UnitStatus


MAX_SP_PER_PILOT = 100
MAX_SP_PER_TRACK = 200
MVP_BONUS_XP = 20 


class PilotTrackPerformance(BaseModel):
    pilot_id: str
    survived: bool = True
    wounds_taken: int = Field(default=0, ge=0, le=6)
    objectives_completed: int = Field(default=0, ge=0)
    kills: int = Field(default=0, ge=0)
    is_mvp: bool = Field(default=False)
    sp_allocated_to_xp: int = Field(
        default=0,
        ge=0,
        le=MAX_SP_PER_PILOT,
        description="Количество SP (до 100 на пилота), конвертируемых в XP (1 SP = 1 XP)",
    )

class UnitTrackOutcome(BaseModel):
    unit_id: str
    status: UnitStatus


class TrackCompletionRequest(BaseModel):
    contract_id: str | None = Field(default=None, description="ID активного контракта (для хронологии)")
    completed_objectives_ids: List[str] = Field(default_factory=list)
    pilot_performances: List[PilotTrackPerformance] = Field(default_factory=list)
    unit_outcomes: List[UnitTrackOutcome] = Field(default_factory=list)
    
    @model_validator(mode="after")
    def validate_sp_conversion_limits(self) -> "TrackCompletionRequest":
        total_sp = sum(p.sp_allocated_to_xp for p in self.pilot_performances)
        if total_sp > MAX_SP_PER_TRACK:
            raise ValueError(
                f"Суммарная конвертация SP в XP за миссию не может превышать {MAX_SP_PER_TRACK} SP (запрошено: {total_sp} SP)"
            )
        mvp_count = sum(1 for p in self.pilot_performances if p.is_mvp)
        if mvp_count > 1:
            raise ValueError("Только один пилот за миссию может быть выбран MVP")
        return self


class XPAllocationResult(BaseModel):
    pilot_id: str
    pilot_name: str
    sp_converted_xp: int
    mvp_bonus_xp: int
    total_xp_gained: int
    new_total_xp: int


class TrackCompletionResponse(BaseModel):
    track_id: str
    sp_earned: int
    total_sp_spent_on_xp: int
    net_sp_gained: int
    new_force_sp: int
    updated_units_count: int
    xp_allocations: List[XPAllocationResult]
    summary: str