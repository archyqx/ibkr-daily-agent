from __future__ import annotations

from datetime import datetime
from typing import Dict, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class OrderIntent(BaseModel):
    intent_id: UUID
    created_at: datetime
    account_id: str
    symbol: str
    side: Literal["buy", "sell"]
    order_type: Literal["LMT", "MKT"]
    tif: Literal["DAY", "GTC"]
    limit_price: Optional[float] = None
    quantity: Optional[float] = None
    notional: Optional[float] = None
    portfolio_pct: Optional[float] = None
    strategy_tag: Optional[str] = None
    playbook_id: Optional[str] = None
    gate_result_id: Optional[UUID] = None
    status: Literal["proposed", "approved", "sent", "cancelled", "rejected", "filled"]
    reason_text: Optional[str] = None

    @field_validator("created_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
            raise ValueError("timestamp must be timezone-aware")
        return value


class OrderEvent(BaseModel):
    event_id: UUID
    intent_id: UUID
    ts: datetime
    event_type: Literal["submitted", "modified", "cancelled", "rejected"]
    payload: Optional[Dict[str, object]] = Field(default=None)

    @field_validator("ts")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
            raise ValueError("timestamp must be timezone-aware")
        return value


class Fill(BaseModel):
    fill_id: UUID
    intent_id: UUID
    ts: datetime
    fill_qty: float
    fill_price: float
    venue: Optional[str] = None
    commission: Optional[float] = None
    liquidity_flag: Optional[str] = None

    @field_validator("ts")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
            raise ValueError("timestamp must be timezone-aware")
        return value
