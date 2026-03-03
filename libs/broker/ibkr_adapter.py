"""IBKR 真实 broker 适配器骨架 — 基于 ib_async。"""

from __future__ import annotations

from datetime import datetime

from libs.schemas.broker import (
    AccountSnapshot,
    ExecutionFill,
    MarketDataMeta,
    OrderSnapshot,
    PositionSnapshot,
)


class IBKRAdapter:
    """ib_async 真实适配器（当前为骨架，方法签名对齐 BrokerAdapter Protocol）。"""

    def __init__(self, host: str, port: int, client_id: int) -> None:
        self.host: str = host
        self.port: int = port
        self.client_id: int = client_id
        self._connected: bool = False

    def connect(self) -> None:
        raise NotImplementedError

    def heartbeat(self) -> None:
        raise NotImplementedError

    def fetch_account_snapshot(self, account_id: str) -> AccountSnapshot:
        del account_id
        raise NotImplementedError

    def fetch_positions_snapshot(self, account_id: str) -> list[PositionSnapshot]:
        del account_id
        raise NotImplementedError

    def fetch_open_orders(self, account_id: str) -> list[OrderSnapshot]:
        del account_id
        raise NotImplementedError

    def fetch_recent_fills(
        self, account_id: str, since_ts: datetime
    ) -> list[ExecutionFill]:
        del account_id
        del since_ts
        raise NotImplementedError

    def fetch_marketdata_meta(self, symbols: list[str]) -> list[MarketDataMeta]:
        del symbols
        raise NotImplementedError

    def precheck_margin(
        self, required_init_margin: float, available_funds: float, buffer: float = 0.05
    ) -> bool:
        """保证金预检：可用资金是否覆盖所需保证金（含缓冲）。"""
        return available_funds >= required_init_margin * (1 + buffer)
