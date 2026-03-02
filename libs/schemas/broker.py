from __future__ import annotations

from datetime import datetime
from typing import Dict, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class BrokerSession(BaseModel):
    session_id: UUID
    broker_name: str = "ibkr"
    account_id: str
    mode: str
    gateway_host: str
    gateway_port: int
    client_id: int
    connected: bool
    started_at: datetime
    last_heartbeat_at: Optional[datetime] = None
    raw_json: Optional[Dict[str, object]] = None

    @field_validator("mode")
    @classmethod
    def validate_mode(cls, value: str) -> str:
        if value not in {"paper", "real"}:
            raise ValueError("mode must be 'paper' or 'real'")
        return value

    @field_validator("started_at", "last_heartbeat_at")
    @classmethod
    def require_timezone(cls, value: Optional[datetime]) -> Optional[datetime]:
        if value is None:
            return value
        if value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
            raise ValueError("timestamp must be timezone-aware")
        return value


class AccountSnapshot(BaseModel):
    snapshot_id: UUID
    account_id: str
    ts: datetime
    base_currency: str
    net_liquidation: Optional[float] = None
    total_cash: Optional[float] = None
    buying_power: Optional[float] = None
    equity_with_loan: Optional[float] = None
    init_margin_req: Optional[float] = None
    maint_margin_req: Optional[float] = None
    available_funds: Optional[float] = None
    unrealized_pnl: Optional[float] = None
    realized_pnl: Optional[float] = None
    gross_position_value: Optional[float] = None
    sma: Optional[float] = None
    raw_json: Optional[Dict[str, object]] = None

    @field_validator("ts")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
            raise ValueError("timestamp must be timezone-aware")
        return value


class PositionSnapshot(BaseModel):
    pos_id: UUID
    account_id: str
    ts: datetime
    symbol: str
    conid: Optional[int] = None
    asset_class: str
    exchange: Optional[str] = None
    currency: Optional[str] = None
    quantity: float
    avg_cost: Optional[float] = None
    market_price: Optional[float] = None
    market_value: Optional[float] = None
    unrealized_pnl: Optional[float] = None
    realized_pnl: Optional[float] = None
    sector: Optional[str] = None
    beta: Optional[float] = None
    raw_json: Optional[Dict[str, object]] = None

    @field_validator("ts")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
            raise ValueError("timestamp must be timezone-aware")
        return value


class OrderSnapshot(BaseModel):
    order_id: UUID
    account_id: str
    ts: datetime
    broker_order_id: Optional[str] = None
    symbol: str
    side: str
    order_type: str
    tif: str
    limit_price: Optional[float] = None
    stop_price: Optional[float] = None
    quantity: Optional[float] = None
    status: str
    submitted_at: Optional[datetime] = None
    raw_json: Optional[Dict[str, object]] = None

    @field_validator("side")
    @classmethod
    def validate_side(cls, value: str) -> str:
        if value not in {"buy", "sell"}:
            raise ValueError("side must be buy or sell")
        return value

    @field_validator("ts", "submitted_at")
    @classmethod
    def require_timezone(cls, value: Optional[datetime]) -> Optional[datetime]:
        if value is None:
            return value
        if value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
            raise ValueError("timestamp must be timezone-aware")
        return value


class ExecutionFill(BaseModel):
    fill_id: UUID
    account_id: str
    ts: datetime
    broker_order_id: Optional[str] = None
    symbol: str
    side: str
    fill_qty: float
    fill_price: float
    commission: Optional[float] = None
    exchange: Optional[str] = None
    liquidity_flag: Optional[str] = None
    raw_json: Optional[Dict[str, object]] = None

    @field_validator("ts")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
            raise ValueError("timestamp must be timezone-aware")
        return value


class MarketDataMeta(BaseModel):
    id: UUID
    symbol: str
    ts: datetime
    is_realtime: bool
    is_delayed: bool
    delayed_seconds: Optional[int] = None
    source: Optional[str] = None
    raw_json: Optional[Dict[str, object]] = None

    @field_validator("ts")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
            raise ValueError("timestamp must be timezone-aware")
        return value
