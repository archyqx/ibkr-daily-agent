from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, HttpUrl, field_validator


def _utc_now() -> datetime:
    return datetime.now(UTC)

def _coerce_dt(v):
    if v is None:
        return None
    if isinstance(v, str):
        v = datetime.fromisoformat(v.replace("Z", "+00:00"))
    if v.tzinfo is None or v.tzinfo.utcoffset(v) is None:
        v = v.replace(tzinfo=UTC)
    return v

class Evidence(BaseModel):
    evidence_id: UUID
    event_id: UUID
    source_name: str
    source_type: Literal["regulator", "exchange", "company_ir", "filing", "media", "social", "other"]
    cred_tier: Literal["S", "A", "B", "C"]
    url: HttpUrl
    url_canonical: HttpUrl | None = None
    domain: str
    title: str | None = None
    snippet: str | None = None
    published_at: datetime | None = None
    retrieved_at: datetime | None = None
    ingested_at: datetime = Field(default_factory=_utc_now)
    content_hash: str
    http_status: int | None = Field(default=None, ge=100, le=599)
    etag: str | None = None
    last_modified: str | None = None
    quote_spans: dict[str, Any] | list[Any] | None = None

    @field_validator("published_at", "retrieved_at", "ingested_at", mode="before")
    @classmethod
    def coerce_datetime_tz(cls, v):
        """
        Goal:
        - allow None (do not crash)
        - accept ISO strings or datetime
        - if datetime is naive -> assume UTC
        - ensure all stored datetimes are timezone-aware
        """
        v2 = _coerce_dt(v)
        if v2 is None:
            return None  # published/retrieved 允许 None
        return v2
