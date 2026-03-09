from __future__ import annotations

from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class Report(BaseModel):
    report_id: UUID
    report_date: date
    created_at: datetime
    sections: dict[str, object]
    md_path: str | None = None
    stats: dict[str, object] | None = None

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
    why: str | None = None
    so_what: str | None = None
    risk_notes: str | None = None
    actions: dict[str, object] | None = None
    horizon: Literal["1d", "1w", "1m"] | None = None
    tickers: list[str] = Field(default_factory=list)
    impact_score: int | None = Field(default=None, ge=0, le=100)
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    evidence_ids: list[UUID]
    quality_flags: list[str] = Field(default_factory=list)
    created_at: datetime

    @field_validator("created_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
            raise ValueError("timestamp must be timezone-aware")
        return value

    @field_validator("evidence_ids")
    @classmethod
    def require_evidence(cls, value: list[UUID]) -> list[UUID]:
        if not value:
            raise ValueError("report items must cite at least one evidence_id")
        return value
