from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel, Field, HttpUrl, field_validator


#libs/schemas/ingest.py
class RssItemIn(BaseModel):
    id: str | None = None
    guid: str | None = None
    title: str
    url: HttpUrl
    published_at: str | None = None
    source_name: str
    source_type: str
    raw: dict[str, object] | None = None
    tickers: list[str] = Field(default_factory=list)
    event_type: str | None = "other"
    snippet: str | None = None


class RssFeedIn(BaseModel):
    items: list[RssItemIn]

    @field_validator("items")
    @classmethod
    def require_items(cls, v: list[RssItemIn]) -> list[RssItemIn]:
        if not v:
            raise ValueError("items must not be empty")
        return v


class IngestResultOut(BaseModel):
    run_id: UUID
    events_inserted: int
    events_skipped: int
    evidence_inserted: int
    links_created: int
    event_ids: list[UUID] = Field(default_factory=list)
    evidence_ids: list[UUID] = Field(default_factory=list)
    items_out: list[ItemOut] = Field(default_factory=list)


class ItemOut(BaseModel):
    input_url: str
    canonical_url: str
    dedup_key: str
    event_id: UUID
    evidence_id: UUID
    event_created: bool
