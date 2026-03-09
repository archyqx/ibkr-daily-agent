from __future__ import annotations

from datetime import datetime
from typing import Literal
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
    limit_price: float | None = None
    quantity: float | None = None
    notional: float | None = None
    portfolio_pct: float | None = None
    strategy_tag: str | None = None
    playbook_id: str | None = None
    gate_result_id: UUID | None = None
    status: Literal["proposed", "approved", "sent", "cancelled", "rejected", "filled"]
    reason_text: str | None = None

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
    payload: dict[str, object] | None = Field(default=None)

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
    venue: str | None = None
    commission: float | None = None
    liquidity_flag: str | None = None

    @field_validator("ts")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
            raise ValueError("timestamp must be timezone-aware")
        return value
