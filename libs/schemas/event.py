from __future__ import annotations

from datetime import datetime
from typing import List, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field, HttpUrl, field_validator


class Event(BaseModel):
    event_id: UUID
    event_time: datetime
    ingested_at: datetime
    title: str
    summary: Optional[str] = None
    content_text: Optional[str] = None
    language: Optional[str] = None
    country: Optional[str] = None
    tickers: List[str] = Field(default_factory=list)
    asset_class: Literal["stock", "etf", "index", "crypto", "rate", "macro", "other"]
    event_type: str
    severity: int = Field(ge=0, le=100)
    dedup_key: str
    canonical_url: Optional[HttpUrl] = None
    source_primary: str
    raw_ref: Optional[str] = None

    @field_validator("event_time", "ingested_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
            raise ValueError("timestamp must be timezone-aware")
        return value
