from __future__ import annotations

from datetime import datetime
from typing import Protocol

from libs.schemas.broker import (
    AccountSnapshot,
    ExecutionFill,
    MarketDataMeta,
    OrderSnapshot,
    PositionSnapshot,
)


class BrokerAdapter(Protocol):
    def connect(self) -> None: ...

    def heartbeat(self) -> None: ...

    def fetch_account_snapshot(self, account_id: str) -> AccountSnapshot: ...

    def fetch_positions_snapshot(self, account_id: str) -> list[PositionSnapshot]: ...

    def fetch_open_orders(self, account_id: str) -> list[OrderSnapshot]: ...

    def fetch_recent_fills(self, account_id: str, since_ts: datetime) -> list[ExecutionFill]: ...

    def fetch_marketdata_meta(self, symbols: list[str]) -> list[MarketDataMeta]: ...
