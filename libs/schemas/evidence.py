from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional, Union
from uuid import UUID

from pydantic import BaseModel, Field, HttpUrl, field_validator


class Evidence(BaseModel):
    evidence_id: UUID
    event_id: UUID
    source_name: str
    source_type: Literal["regulator", "exchange", "company_ir", "filing", "media", "social", "other"]
    cred_tier: Literal["S", "A", "B", "C"]
    url: HttpUrl
    url_canonical: Optional[HttpUrl] = None
    domain: str
    title: Optional[str] = None
    snippet: Optional[str] = None
    published_at: Optional[datetime] = None
    retrieved_at: datetime
    content_hash: str
    http_status: Optional[int] = Field(default=None, ge=100, le=599)
    etag: Optional[str] = None
    last_modified: Optional[str] = None
    quote_spans: Optional[Union[Dict[str, Any], List[Any]]] = None

    @field_validator("published_at", "retrieved_at")
    @classmethod
    def ensure_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
            raise ValueError("timestamp must be timezone-aware")
        return value
