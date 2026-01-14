from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class Odds(BaseModel):
    odds_id: UUID
    event_id: UUID
    model_version: str
    horizon: Literal["1d", "1w", "1m"]
    direction: Literal["up", "down", "neutral"]
    p_up: float = Field(ge=0.0, le=1.0)
    p_down: float = Field(ge=0.0, le=1.0)
    p_neutral: float = Field(ge=0.0, le=1.0)
    impact_score: int = Field(ge=0, le=100)
    confidence: float = Field(ge=0.0, le=1.0)
    drivers: Optional[Dict[str, Any]] = None
    used_evidence_ids: List[UUID]
    created_at: datetime

    @field_validator("created_at")
    @classmethod
    def ensure_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
            raise ValueError("timestamp must be timezone-aware")
        return value

    @field_validator("used_evidence_ids")
    @classmethod
    def require_evidence(cls, value: List[UUID]) -> List[UUID]:
        if not value:
            raise ValueError("used_evidence_ids must be non-empty")
        return value
