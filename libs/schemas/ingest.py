from __future__ import annotations

from typing import Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field, HttpUrl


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


class IngestResultOut(BaseModel):
    run_id: UUID
    events_inserted: int
    events_skipped: int
    evidence_inserted: int
    links_created: int
