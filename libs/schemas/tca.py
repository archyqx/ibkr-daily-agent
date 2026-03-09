from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class TCAMetrics(BaseModel):
    tca_id: UUID
    intent_id: UUID
    ts: datetime
    signal_price: float | None = None
    decision_price: float | None = None
    arrival_price: float | None = None
    mid_price: float | None = None
    vwap_price: float | None = None
    benchmark_type: Literal["mid", "vwap", "close", "open", "custom"]
    slippage_bps: float | None = Field(default=None, ge=-10000, le=10000)
    implementation_shortfall_bps: float | None = Field(default=None, ge=-10000, le=10000)
    notes: str | None = None

    @field_validator("ts")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
            raise ValueError("timestamp must be timezone-aware")
        return value
