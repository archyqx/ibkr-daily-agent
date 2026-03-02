from __future__ import annotations

from datetime import date, datetime
from typing import Dict, List, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class Report(BaseModel):
    report_id: UUID
    report_date: date
    created_at: datetime
    sections: Dict[str, object]
    md_path: Optional[str] = None
    stats: Optional[Dict[str, object]] = None

    @field_validator("created_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
            raise ValueError("timestamp must be timezone-aware")
        return value


class ReportItem(BaseModel):
    item_id: UUID
    report_id: UUID
    section: Literal["facts", "watchlist", "odds", "risk", "playbooks"]
    title: str
    claim: str
    why: Optional[str] = None
    so_what: Optional[str] = None
    risk_notes: Optional[str] = None
    actions: Optional[Dict[str, object]] = None
    horizon: Optional[Literal["1d", "1w", "1m"]] = None
    tickers: List[str] = Field(default_factory=list)
    impact_score: Optional[int] = Field(default=None, ge=0, le=100)
    confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    evidence_ids: List[UUID]
    quality_flags: List[str] = Field(default_factory=list)
    created_at: datetime

    @field_validator("created_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
            raise ValueError("timestamp must be timezone-aware")
        return value

    @field_validator("evidence_ids")
    @classmethod
    def require_evidence(cls, value: List[UUID]) -> List[UUID]:
        if not value:
            raise ValueError("report items must cite at least one evidence_id")
        return value
