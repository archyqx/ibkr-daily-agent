from __future__ import annotations

from datetime import datetime
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class EvidenceOut(BaseModel):
    evidence_id: UUID
    event_id: UUID
    source_name: str
    source_type: str
    cred_tier: str
    url: str
    url_canonical: Optional[str] = None
    domain: str
    title: Optional[str] = None
    snippet: Optional[str] = None
    published_at: Optional[datetime] = None
    retrieved_at: datetime
    content_hash: str


class EvidenceListOut(BaseModel):
    items: List[EvidenceOut]
    next_cursor: Optional[str] = None


class EventOut(BaseModel):
    event_id: UUID
    event_time: datetime
    ingested_at: datetime
    title: str
    summary: Optional[str] = None
    content_text: Optional[str] = None
    tickers: List[str] = Field(default_factory=list)
    asset_class: str
    event_type: str
    severity: int
    dedup_key: str
    canonical_url: Optional[str] = None
    source_primary: str
    raw_ref: Optional[str] = None


class EventListOut(BaseModel):
    items: List[EventOut]
    next_cursor: Optional[str] = None


class EventEvidenceOut(BaseModel):
    event_id: UUID
    evidence: EvidenceOut
    link_created_at: Optional[datetime] = None
    is_primary: Optional[bool] = None
    rank: Optional[int] = None
