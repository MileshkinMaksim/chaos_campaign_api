from datetime import datetime
from typing import Any, Dict, Optional
from pydantic import BaseModel, ConfigDict
from app.db.models.track_log import LogCategory, LogEventType


class TrackLogResponse(BaseModel):
    id: str
    force_id: str
    contract_id: Optional[str] = None
    track_id: Optional[str] = None
    category: LogCategory
    event_type: LogEventType
    title: str
    description: str
    sp_delta: int = 0
    reputation_delta: int = 0
    metadata_json: Dict[str, Any] = {}
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)