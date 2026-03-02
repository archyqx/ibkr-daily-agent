from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class TCAMetrics(BaseModel):
    tca_id: UUID
    intent_id: UUID
    ts: datetime
    signal_price: Optional[float] = None
    decision_price: Optional[float] = None
    arrival_price: Optional[float] = None
    mid_price: Optional[float] = None
    vwap_price: Optional[float] = None
    benchmark_type: Literal["mid", "vwap", "close", "open", "custom"]
    slippage_bps: Optional[float] = Field(default=None, ge=-10000, le=10000)
    implementation_shortfall_bps: Optional[float] = Field(default=None, ge=-10000, le=10000)
    notes: Optional[str] = None

    @field_validator("ts")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
            raise ValueError("timestamp must be timezone-aware")
        return value
