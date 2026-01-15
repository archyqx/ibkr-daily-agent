from __future__ import annotations

from typing import Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field, HttpUrl
from pydantic import field_validator


class RssItemIn(BaseModel):
    id: Optional[str] = None
    guid: Optional[str] = None
    title: str
    url: HttpUrl
    published_at: Optional[str] = None
    source_name: str
    source_type: str
    raw: Optional[Dict[str, object]] = None
    tickers: List[str] = Field(default_factory=list)
    event_type: Optional[str] = "other"
    snippet: Optional[str] = None


class RssFeedIn(BaseModel):
    items: List[RssItemIn]

    @field_validator("items")
    @classmethod
    def require_items(cls, v: List[RssItemIn]) -> List[RssItemIn]:
        if not v:
            raise ValueError("items must not be empty")
        return v


class IngestResultOut(BaseModel):
    run_id: UUID
    events_inserted: int
    events_skipped: int
    evidence_inserted: int
    links_created: int
    event_ids: List[UUID] = Field(default_factory=list)
    evidence_ids: List[UUID] = Field(default_factory=list)
