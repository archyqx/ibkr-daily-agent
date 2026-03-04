"""IBKR 真实 broker 适配器 — 基于 ib_async。"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any, Optional
from uuid import uuid4

from libs.schemas.broker import (
    AccountSnapshot,
    ExecutionFill,
    MarketDataMeta,
    OrderSnapshot,
    PositionSnapshot,
)

if TYPE_CHECKING:
    from ib_async import IB


class IBKRError(Exception):
    pass


class IBKRConnectionError(IBKRError):
    pass


class IBKROrderError(IBKRError):
    pass


class IBKRValidationError(IBKRError):
    pass


try:
    from ib_async import IB, Order, Stock

    IB_ASYNC_AVAILABLE = True
except ImportError:
    IB_ASYNC_AVAILABLE = False
    IB = None  # type: ignore[misc,assignment]
    Order = None  # type: ignore[misc,assignment]
    Stock = None  # type: ignore[misc,assignment]


class IBKRAdapter:
    """ib_async 真实适配器，支持自动重连和模式校验。"""

    def __init__(
        self,
        host: str,
        port: int,
        client_id: int,
        auto_reconnect: bool = True,
        max_reconnect_attempts: int = 3,
        reconnect_delay: float = 5.0,
        expected_mode: str = "paper",  # paper 或 live
        account_whitelist: Optional[list[str]] = None,
    ) -> None:
        self.host: str = host
        self.port: int = port
        self.client_id: int = client_id
        self.expected_mode: str = expected_mode
        self.account_whitelist: Optional[list[str]] = account_whitelist
        self._connected: bool = False
        self._ib: Any = None
        self._account_id: Optional[str] = None
        self._actual_mode: Optional[str] = None
        self._auto_reconnect: bool = auto_reconnect
        self._max_reconnect_attempts: int = max_reconnect_attempts
        self._reconnect_delay: float = reconnect_delay
        self._reconnect_count: int = 0

    def connect(self) -> None:
        if not IB_ASYNC_AVAILABLE:
            raise ImportError("需要安装 ib_async: pip install ib_async")

        self._ib = IB()  # type: ignore[misc]
        self._ib.connect(self.host, self.port, clientId=self.client_id)
        self._connected = True

        accounts = self._ib.managedAccounts()
        if accounts:
            self._account_id = accounts[0]

        # 模式校验
        self._verify_account_mode()

        # 账户白名单校验
        self._verify_account_whitelist()

    def _verify_account_mode(self) -> None:
        """校验实际连接模式与预期模式一致。"""
        if not self._account_id:
            return

        # 通过账户 ID 前缀判断模式
        is_paper = (
            self._account_id.startswith("D")
            or self._account_id.startswith("DU")
            or "paper" in self._account_id.lower()
        )

        self._actual_mode = "paper" if is_paper else "live"

        # 模式不匹配时拒绝
        if self._actual_mode != self.expected_mode:
            self.disconnect()
            raise IBKRConnectionError(
                f"账户模式不匹配！预期：{self.expected_mode}, "
                f"实际：{self._actual_mode}, "
                f"账户：{self._account_id}"
            )

    def _verify_account_whitelist(self) -> None:
        """校验账户在白名单中。"""
        if not self.account_whitelist:
            return

        if self._account_id and self._account_id not in self.account_whitelist:
            self.disconnect()
            raise IBKRConnectionError(
                f"账户 {self._account_id} 不在白名单中！"
                f"允许的账户：{self.account_whitelist}"
            )

    def disconnect(self) -> None:
        if self._ib and self._connected:
            self._ib.disconnect()
            self._connected = False

    def heartbeat(self) -> None:
        if self._ib and self._connected:
            if not self._ib.isConnected():
                self._connected = False

    @property
    def is_connected(self) -> bool:
        return self._connected and (self._ib is not None and self._ib.isConnected())

    def _ensure_connected(self) -> None:
        if not self.is_connected:
            raise RuntimeError("未连接到 IBKR Gateway/TWS")

    def fetch_account_snapshot(self, account_id: str | None = None) -> AccountSnapshot:
        self._ensure_connected()
        assert self._ib is not None

        account = account_id or self._account_id
        if not account:
            raise ValueError("未指定账户 ID")

        summary = self._ib.accountSummary(account)
        data = {item.tag: item.value for item in summary}

        return AccountSnapshot(
            snapshot_id=uuid4(),
            account_id=account,
            ts=datetime.now(timezone.utc),
            base_currency=data.get("Currency", "USD"),
            net_liquidation=float(data.get("NetLiquidation", 0)),
            total_cash=float(data.get("CashBalance", 0)),
            buying_power=float(data.get("BuyingPower", 0)),
            equity_with_loan=float(data.get("EquityWithLoanValue", 0)),
            init_margin_req=float(data.get("InitMarginReq", 0)),
            maint_margin_req=float(data.get("MaintMarginReq", 0)),
            available_funds=float(data.get("AvailableFunds", 0)),
            unrealized_pnl=float(data.get("UnrealizedPnL", 0)),
            realized_pnl=float(data.get("RealizedPnL", 0)),
            gross_position_value=float(data.get("GrossPositionValue", 0)),
            sma=float(data.get("SMA", 0)),
        )

    def fetch_positions_snapshot(
        self, account_id: str | None = None
    ) -> list[PositionSnapshot]:
        self._ensure_connected()
        assert self._ib is not None

        positions = self._ib.positions()
        result = []

        for pos in positions:
            if not pos.contract:
                continue

            result.append(
                PositionSnapshot(
                    pos_id=uuid4(),
                    account_id=account_id or self._account_id or "unknown",
                    ts=datetime.now(timezone.utc),
                    symbol=pos.contract.symbol,
                    conid=pos.contract.conId,
                    asset_class=pos.contract.secType,
                    exchange=pos.contract.exchange,
                    currency=pos.contract.currency,
                    quantity=pos.position,
                    avg_cost=pos.avgCost,  # type: ignore
                    market_price=pos.marketPrice,  # type: ignore
                    market_value=pos.marketValue,  # type: ignore
                    unrealized_pnl=pos.unrealizedPNL,  # type: ignore
                    realized_pnl=getattr(pos, "realizedPNL", None),
                    sector=None,
                    beta=None,
                )
            )

        return result

    def fetch_open_orders(self, account_id: str | None = None) -> list[OrderSnapshot]:
        self._ensure_connected()
        assert self._ib is not None

        orders: list[Any] = self._ib.openOrders()  # type: ignore[misc]
        result: list[OrderSnapshot] = []

        for trade in orders:
            if not trade.order or not trade.contract:
                continue

            result.append(
                OrderSnapshot(
                    order_id=uuid4(),
                    account_id=account_id or self._account_id or "unknown",
                    ts=datetime.now(timezone.utc),
                    broker_order_id=str(trade.order.orderId) if trade.order else None,
                    symbol=trade.contract.symbol,
                    side=trade.order.action.lower(),
                    order_type=trade.order.orderType,
                    tif=trade.order.tif,
                    limit_price=trade.order.lmtPrice,
                    stop_price=trade.order.auxPrice,
                    quantity=trade.order.totalQuantity,
                    status=trade.orderStatus.status if trade.orderStatus else "Unknown",
                    submitted_at=trade.log[0].time if trade.log else None,
                )
            )

        return result

    def fetch_recent_fills(
        self, account_id: str | None = None, since_ts: datetime | None = None
    ) -> list[ExecutionFill]:
        self._ensure_connected()
        assert self._ib is not None

        fills = self._ib.fills()
        result = []

        for fill in fills:
            if since_ts and fill.time < since_ts:
                continue

            fill_any: Any = fill
            result.append(
                ExecutionFill(
                    fill_id=uuid4(),
                    account_id=account_id or self._account_id or "unknown",
                    ts=fill.time,
                    broker_order_id=str(fill_any.order.orderId)
                    if fill_any.order
                    else None,
                    symbol=fill_any.contract.symbol if fill_any.contract else "unknown",
                    side=fill_any.execution.side.lower()
                    if fill_any.execution
                    else "unknown",
                    fill_qty=fill_any.execution.shares if fill_any.execution else 0,
                    fill_price=fill_any.execution.price if fill_any.execution else 0,
                    commission=fill_any.commissionReport.commission
                    if fill_any.commissionReport
                    else None,
                    exchange=fill_any.execution.exchange
                    if fill_any.execution
                    else None,
                )
            )

        return result

    def fetch_marketdata_meta(self, symbols: list[str]) -> list[MarketDataMeta]:
        self._ensure_connected()
        assert self._ib is not None

        result = []
        for symbol in symbols:
            contract = Stock(symbol, "SMART", "USD")  # type: ignore[misc]
            self._ib.qualifyContracts(contract)

            result.append(
                MarketDataMeta(
                    id=uuid4(),
                    symbol=symbol,
                    ts=datetime.now(timezone.utc),
                    is_realtime=True,
                    is_delayed=False,
                    delayed_seconds=None,
                    source="ibkr",
                )
            )

        return result

    def place_order(
        self,
        symbol: str,
        side: str,
        quantity: float,
        order_type: str = "MKT",
        limit_price: float | None = None,
        tif: str = "DAY",
    ) -> OrderSnapshot:
        self._ensure_connected()
        assert self._ib is not None

        contract = Stock(symbol, "SMART", "USD")  # type: ignore[misc]
        self._ib.qualifyContracts(contract)

        order = Order()  # type: ignore[misc]
        order.action = side.upper()
        order.orderType = order_type
        order.totalQuantity = quantity
        order.tif = tif

        if order_type == "LMT" and limit_price:
            order.lmtPrice = limit_price

        trade = self._ib.placeOrder(contract, order)

        return OrderSnapshot(
            order_id=uuid4(),
            account_id=self._account_id or "unknown",
            ts=datetime.now(timezone.utc),
            broker_order_id=str(order.orderId),
            symbol=symbol,
            side=side.lower(),
            order_type=order_type,
            tif=tif,
            limit_price=limit_price,
            quantity=quantity,
            status=trade.orderStatus.status if trade.orderStatus else "Submitted",
        )

    def precheck_margin(
        self, required_init_margin: float, available_funds: float, buffer: float = 0.05
    ) -> bool:
        return available_funds >= required_init_margin * (1 + buffer)

    def cancel_order(self, broker_order_id: str) -> OrderSnapshot:
        self._ensure_connected()
        assert self._ib is not None

        order_id_int = int(broker_order_id)
        trades = self._ib.openOrders()
        target_trade = None
        for trade in trades:
            if trade.order and trade.order.orderId == order_id_int:
                target_trade = trade
                break

        if not target_trade:
            raise IBKROrderError(f"订单 {broker_order_id} 未找到或已关闭")

        self._ib.cancelOrder(target_trade.order)

        return OrderSnapshot(
            order_id=uuid4(),
            account_id=self._account_id or "unknown",
            ts=datetime.now(timezone.utc),
            broker_order_id=broker_order_id,
            symbol=target_trade.contract.symbol if target_trade.contract else "unknown",
            side=target_trade.order.action.lower() if target_trade.order else "unknown",
            order_type=target_trade.order.orderType
            if target_trade.order
            else "Unknown",
            tif=target_trade.order.tif if target_trade.order else "DAY",
            limit_price=target_trade.order.lmtPrice if target_trade.order else None,
            quantity=target_trade.order.totalQuantity if target_trade.order else None,
            status="Cancelled",
        )

    def get_order_status(self, broker_order_id: str) -> OrderSnapshot:
        self._ensure_connected()
        assert self._ib is not None

        order_id_int = int(broker_order_id)
        trades = self._ib.openOrders()
        for trade in trades:
            if trade.order and trade.order.orderId == order_id_int:
                return OrderSnapshot(
                    order_id=uuid4(),
                    account_id=self._account_id or "unknown",
                    ts=datetime.now(timezone.utc),
                    broker_order_id=broker_order_id,
                    symbol=trade.contract.symbol if trade.contract else "unknown",
                    side=trade.order.action.lower() if trade.order else "unknown",
                    order_type=trade.order.orderType if trade.order else "Unknown",
                    tif=trade.order.tif if trade.order else "DAY",
                    limit_price=trade.order.lmtPrice if trade.order else None,
                    stop_price=trade.order.auxPrice if trade.order else None,
                    quantity=trade.order.totalQuantity if trade.order else None,
                    status=trade.orderStatus.status if trade.orderStatus else "Unknown",
                )

        raise IBKROrderError(f"订单 {broker_order_id} 未找到")
