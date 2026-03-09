from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, field_validator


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
    last_heartbeat_at: datetime | None = None
    raw_json: dict[str, object] | None = None

    @field_validator("mode")
    @classmethod
    def validate_mode(cls, value: str) -> str:
        if value not in {"paper", "real"}:
            raise ValueError("mode must be 'paper' or 'real'")
        return value

    @field_validator("started_at", "last_heartbeat_at")
    @classmethod
    def require_timezone(cls, value: datetime | None) -> datetime | None:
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
    net_liquidation: float | None = None
    total_cash: float | None = None
    buying_power: float | None = None
    equity_with_loan: float | None = None
    init_margin_req: float | None = None
    maint_margin_req: float | None = None
    available_funds: float | None = None
    unrealized_pnl: float | None = None
    realized_pnl: float | None = None
    gross_position_value: float | None = None
    sma: float | None = None
    raw_json: dict[str, object] | None = None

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
    conid: int | None = None
    asset_class: str
    exchange: str | None = None
    currency: str | None = None
    quantity: float
    avg_cost: float | None = None
    market_price: float | None = None
    market_value: float | None = None
    unrealized_pnl: float | None = None
    realized_pnl: float | None = None
    sector: str | None = None
    beta: float | None = None
    raw_json: dict[str, object] | None = None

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
    broker_order_id: str | None = None
    symbol: str
    side: str
    order_type: str
    tif: str
    limit_price: float | None = None
    stop_price: float | None = None
    quantity: float | None = None
    status: str
    submitted_at: datetime | None = None
    raw_json: dict[str, object] | None = None

    @field_validator("side")
    @classmethod
    def validate_side(cls, value: str) -> str:
        if value not in {"buy", "sell"}:
            raise ValueError("side must be buy or sell")
        return value

    @field_validator("ts", "submitted_at")
    @classmethod
    def require_timezone(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return value
        if value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
            raise ValueError("timestamp must be timezone-aware")
        return value


class ExecutionFill(BaseModel):
    fill_id: UUID
    account_id: str
    ts: datetime
    broker_order_id: str | None = None
    symbol: str
    side: str
    fill_qty: float
    fill_price: float
    commission: float | None = None
    exchange: str | None = None
    liquidity_flag: str | None = None
    raw_json: dict[str, object] | None = None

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
    delayed_seconds: int | None = None
    source: str | None = None
    raw_json: dict[str, object] | None = None

    @field_validator("ts")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
            raise ValueError("timestamp must be timezone-aware")
        return value
