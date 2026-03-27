from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Optional

from pydantic import BaseModel


class IncidentOut(BaseModel):
    id: str
    created_at: datetime
    event_type: str
    severity: str
    track_id: Optional[int] = None
    safety_score: int
    details: Dict[str, Any] = {}

