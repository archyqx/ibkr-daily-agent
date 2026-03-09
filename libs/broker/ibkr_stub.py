from __future__ import annotations

from datetime import datetime

from libs.broker.base import BrokerAdapter
from libs.schemas.broker import (
    AccountSnapshot,
    ExecutionFill,
    MarketDataMeta,
    OrderSnapshot,
    PositionSnapshot,
)


class IBKRAdapterStub(BrokerAdapter):
    """
    Placeholder adapter for IBKR Gateway (host/port/client_id). Real implementation will map IBKR API responses
    to broker-agnostic schemas and handle session management.
    """

    def connect(self) -> None:
        raise NotImplementedError("IBKR adapter connect not implemented")

    def heartbeat(self) -> None:
        raise NotImplementedError("IBKR adapter heartbeat not implemented")

    def fetch_account_snapshot(self, account_id: str) -> AccountSnapshot:
        raise NotImplementedError("IBKR adapter fetch_account_snapshot not implemented")

    def fetch_positions_snapshot(self, account_id: str) -> list[PositionSnapshot]:
        raise NotImplementedError("IBKR adapter fetch_positions_snapshot not implemented")

    def fetch_open_orders(self, account_id: str) -> list[OrderSnapshot]:
        raise NotImplementedError("IBKR adapter fetch_open_orders not implemented")

    def fetch_recent_fills(self, account_id: str, since_ts: datetime) -> list[ExecutionFill]:
        raise NotImplementedError("IBKR adapter fetch_recent_fills not implemented")

    def fetch_marketdata_meta(self, symbols: list[str]) -> list[MarketDataMeta]:
        raise NotImplementedError("IBKR adapter fetch_marketdata_meta not implemented")
