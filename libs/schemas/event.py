from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field, HttpUrl, field_validator


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _coerce_dt(v):
    """
    Accept: None | datetime | ISO string
    Normalize: naive datetime -> UTC aware
    """
    if v is None:
        return None
    if isinstance(v, str):
        v = datetime.fromisoformat(v.replace("Z", "+00:00"))
    if not isinstance(v, datetime):
        raise TypeError("timestamp must be datetime or ISO string")
    if v.tzinfo is None or v.tzinfo.utcoffset(v) is None:
        v = v.replace(tzinfo=timezone.utc)
    return v


class Event(BaseModel):
    event_id: UUID

    # source/event time (we will set to published_at or ingested_at in service)
    event_time: datetime

    # human-friendly/semantic event time (same rule as event_time)
    occurred_at: datetime = Field(default_factory=_utc_now)

    # system ingest time (always set by us)
    ingested_at: datetime = Field(default_factory=_utc_now)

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

    @field_validator("event_time", "occurred_at", "ingested_at", mode="before")
    @classmethod
    def coerce_timezone(cls, v):
        v2 = _coerce_dt(v)
        # event_time/occurred_at/ingested_at 都不允许最终为 None（避免报表/排序麻烦）
        return v2 or _utc_now()
