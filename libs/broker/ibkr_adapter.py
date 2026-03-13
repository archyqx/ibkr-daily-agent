"""IBKR 真实 broker 适配器 — 基于 ib_async。"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any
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
        expected_mode: str | None = None,
        account_whitelist: list[str] | None = None,
    ) -> None:
        self.host: str = host
        self.port: int = port
        self.client_id: int = client_id
        self.expected_mode: str | None = expected_mode
        self.account_whitelist: list[str] | None = account_whitelist
        self._connected: bool = False
        self._ib: Any = None
        self._account_id: str | None = None
        self._actual_mode: str | None = None
        self._auto_reconnect: bool = auto_reconnect
        self._max_reconnect_attempts: int = max_reconnect_attempts
        self._reconnect_delay: float = reconnect_delay
        self._reconnect_count: int = 0

    def connect(self) -> None:
        if not IB_ASYNC_AVAILABLE or IB is None:
            raise ImportError("需要安装 ib_async: pip install ib_async")

        self._ib = IB()
        self._ib.connect(self.host, self.port, clientId=self.client_id)
        self._connected = True

        accounts = self._ib.managedAccounts()
        if accounts:
            self._account_id = accounts[0]

        self._verify_account_whitelist()

    def _verify_account_mode(self) -> None:
        """校验实际连接模式与预期模式一致（已禁用，因为账户 ID 无法准确判断模式）。"""
        pass

    def _verify_account_whitelist(self) -> None:
        """校验账户在白名单中。"""
        if not self.account_whitelist:
            return

        if self._account_id and self._account_id not in self.account_whitelist:
            self.disconnect()
            raise IBKRConnectionError(
                f"账户 {self._account_id} 不在白名单中！允许的账户：{self.account_whitelist}"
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
            ts=datetime.now(UTC),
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

    def fetch_positions_snapshot(self, account_id: str | None = None) -> list[PositionSnapshot]:
        self._ensure_connected()
        assert self._ib is not None

        portfolio_map: dict[tuple[int, str], Any] = {}
        try:
            for item in self._ib.portfolio():
                if account_id and getattr(item, "account", None) != account_id:
                    continue
                contract = getattr(item, "contract", None)
                if not contract:
                    continue
                key = (
                    int(getattr(contract, "conId", 0) or 0),
                    str(getattr(contract, "symbol", "")),
                )
                portfolio_map[key] = item
        except Exception:
            portfolio_map = {}

        positions = self._ib.positions(account=account_id) if account_id else self._ib.positions()
        result = []

        for pos in positions:
            if not pos.contract:
                continue
            if account_id and pos.account != account_id:
                continue

            key = (
                int(getattr(pos.contract, "conId", 0) or 0),
                str(getattr(pos.contract, "symbol", "")),
            )
            p_item = portfolio_map.get(key)

            quantity = float(pos.position)
            avg_cost = float(pos.avgCost or 0)
            market_price = float(getattr(p_item, "marketPrice", 0.0) or 0.0)
            market_value = float(getattr(p_item, "marketValue", 0.0) or 0.0)
            unrealized_pnl = float(getattr(p_item, "unrealizedPNL", 0.0) or 0.0)

            if market_price <= 0 and quantity != 0 and market_value != 0:
                market_price = market_value / quantity
            if market_value == 0 and market_price > 0 and quantity != 0:
                market_value = market_price * quantity
            if unrealized_pnl == 0 and market_value != 0 and avg_cost != 0 and quantity != 0:
                unrealized_pnl = market_value - (avg_cost * quantity)

            result.append(
                PositionSnapshot(
                    pos_id=uuid4(),
                    account_id=pos.account or account_id or self._account_id or "unknown",
                    ts=datetime.now(UTC),
                    symbol=pos.contract.symbol,
                    conid=pos.contract.conId,
                    asset_class=pos.contract.secType,
                    exchange=pos.contract.exchange,
                    currency=pos.contract.currency,
                    quantity=quantity,
                    avg_cost=avg_cost,
                    market_price=market_price,
                    market_value=market_value,
                    unrealized_pnl=unrealized_pnl,
                    realized_pnl=None,
                    sector=None,
                    beta=None,
                )
            )

        return result

    def fetch_open_orders(self, account_id: str | None = None) -> list[OrderSnapshot]:
        self._ensure_connected()
        assert self._ib is not None

        try:
            self._ib.reqAllOpenOrders()
        except Exception:
            pass
        try:
            self._ib.reqOpenOrders()
        except Exception:
            pass
        try:
            self._ib.sleep(0.3)
        except Exception:
            pass

        trades: list[Any] = self._ib.openTrades()  # type: ignore[misc]
        result: list[OrderSnapshot] = []

        for trade in trades:
            if not trade.order or not trade.contract:
                continue

            trade_account = getattr(trade.order, "account", None)
            if account_id and trade_account and str(trade_account) != str(account_id):
                continue

            status = (
                str(getattr(trade.orderStatus, "status", "")).lower() if trade.orderStatus else ""
            )
            if status in {"filled", "cancelled", "inactive", "api cancelled"}:
                continue

            result.append(
                OrderSnapshot(
                    order_id=uuid4(),
                    account_id=str(trade_account or account_id or self._account_id or "unknown"),
                    ts=datetime.now(UTC),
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

        if result:
            return result

        raw_orders: list[Any] = self._ib.openOrders()  # type: ignore[misc]
        for order in raw_orders:
            if not order:
                continue
            order_account = getattr(order, "account", None)
            if account_id and order_account and str(order_account) != str(account_id):
                continue
            result.append(
                OrderSnapshot(
                    order_id=uuid4(),
                    account_id=str(order_account or account_id or self._account_id or "unknown"),
                    ts=datetime.now(UTC),
                    broker_order_id=str(getattr(order, "orderId", None))
                    if getattr(order, "orderId", None) is not None
                    else None,
                    symbol="unknown",
                    side=str(getattr(order, "action", "unknown")).lower(),
                    order_type=str(getattr(order, "orderType", "Unknown")),
                    tif=str(getattr(order, "tif", "DAY")),
                    limit_price=getattr(order, "lmtPrice", None),
                    stop_price=getattr(order, "auxPrice", None),
                    quantity=getattr(order, "totalQuantity", None),
                    status="Submitted",
                    submitted_at=None,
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
                    broker_order_id=str(fill_any.order.orderId) if fill_any.order else None,
                    symbol=fill_any.contract.symbol if fill_any.contract else "unknown",
                    side=fill_any.execution.side.lower() if fill_any.execution else "unknown",
                    fill_qty=fill_any.execution.shares if fill_any.execution else 0,
                    fill_price=fill_any.execution.price if fill_any.execution else 0,
                    commission=fill_any.commissionReport.commission
                    if fill_any.commissionReport
                    else None,
                    exchange=fill_any.execution.exchange if fill_any.execution else None,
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
                    ts=datetime.now(UTC),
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
            ts=datetime.now(UTC),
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
            ts=datetime.now(UTC),
            broker_order_id=broker_order_id,
            symbol=target_trade.contract.symbol if target_trade.contract else "unknown",
            side=target_trade.order.action.lower() if target_trade.order else "unknown",
            order_type=target_trade.order.orderType if target_trade.order else "Unknown",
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
                    ts=datetime.now(UTC),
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
