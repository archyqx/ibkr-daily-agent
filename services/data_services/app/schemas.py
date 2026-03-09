from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class EvidenceOut(BaseModel):
    evidence_id: UUID
    event_id: UUID
    source_name: str
    source_type: str
    cred_tier: str
    url: str
    url_canonical: str | None = None
    domain: str
    title: str | None = None
    snippet: str | None = None
    published_at: datetime | None = None
    retrieved_at: datetime
    content_hash: str


class EvidenceListOut(BaseModel):
    items: list[EvidenceOut]
    next_cursor: str | None = None


class EventOut(BaseModel):
    event_id: UUID
    event_time: datetime
    ingested_at: datetime
    title: str
    summary: str | None = None
    content_text: str | None = None
    tickers: list[str] = Field(default_factory=list)
    asset_class: str
    event_type: str
    severity: int
    dedup_key: str
    canonical_url: str | None = None
    source_primary: str
    raw_ref: str | None = None


class EventListOut(BaseModel):
    items: list[EventOut]
    next_cursor: str | None = None


class EventEvidenceOut(BaseModel):
    event_id: UUID
    evidence: EvidenceOut
    link_created_at: datetime | None = None
    is_primary: bool | None = None
    rank: int | None = None
