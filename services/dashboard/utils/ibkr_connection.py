"""IBKR 连接管理器 - 单例模式避免重复连接。"""

# pyright: reportMissingImports=false

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)

_ibkr_connections: dict[str, Any] = {}
_DEFAULT_CLIENT_ID = 101


def get_ibkr_connection(
    host: str = "127.0.0.1",
    port: int = 4002,
    client_id: int | None = None,
) -> tuple[Any, int]:
    """获取或创建 IBKR 连接。

    使用单例模式，同一个 client_id 只创建一个连接。

    Args:
        host: Gateway 主机
        port: Gateway 端口
        client_id: 客户端 ID，如果为 None 则自动生成

    Returns:
        (IB 实例, 实际使用的 client_id)
    """
    try:
        from ib_async import IB
    except ImportError:
        raise ImportError("需要安装 ib_async: pip install ib_async")

    if client_id is None:
        client_id = _DEFAULT_CLIENT_ID

    conn_key = f"{host}:{port}:{client_id}"

    if conn_key in _ibkr_connections:
        ib = _ibkr_connections[conn_key]
        if ib.isConnected():
            return ib, client_id
        else:
            del _ibkr_connections[conn_key]

    ib = IB()
    ib.connect(host, port, clientId=client_id)
    _ibkr_connections[conn_key] = ib
    logger.info(f"创建新 IBKR 连接: {conn_key}")

    return ib, client_id


def close_all_connections() -> None:
    """关闭所有 IBKR 连接。"""
    global _ibkr_connections

    for conn_key, ib in list(_ibkr_connections.items()):
        try:
            if ib.isConnected():
                ib.disconnect()
                logger.info(f"关闭 IBKR 连接: {conn_key}")
        except Exception as e:
            logger.warning(f"关闭连接失败: {conn_key}, 错误: {e}")

    _ibkr_connections = {}


def get_account_snapshot_cached(account_id: str, ttl_seconds: int = 30) -> dict[str, float] | None:
    """获取账户快照（带缓存）。

    Args:
        account_id: 账户 ID
        ttl_seconds: 缓存时间（秒）

    Returns:
        账户快照字典
    """
    import time

    cache_file = f"/tmp/ibkr_cache_{account_id}.txt"

    try:
        import os

        if os.path.exists(cache_file):
            with open(cache_file) as f:
                content = f.read().split("|")
                if len(content) == 5:
                    cached_time = float(content[0])
                    if time.time() - cached_time < ttl_seconds:
                        return {
                            "net_liquidation": float(content[1]),
                            "available_funds": float(content[2]),
                            "gross_position_value": float(content[3]),
                            "unrealized_pnl": float(content[4]),
                        }
    except Exception:
        pass

    from libs.settings import get_settings

    settings = get_settings()

    try:
        ib, _ = get_ibkr_connection(
            host=settings.ibkr_gateway_host,
            port=settings.ibkr_gateway_port_auto,
        )

        summary = ib.accountSummary(account_id)
        data = {item.tag: item.value for item in summary}

        snapshot = {
            "net_liquidation": float(data.get("NetLiquidation", 0)),
            "available_funds": float(data.get("AvailableFunds", 0)),
            "gross_position_value": float(data.get("GrossPositionValue", 0)),
            "unrealized_pnl": float(data.get("UnrealizedPnL", 0)),
        }

        try:
            with open(cache_file, "w") as f:
                f.write(
                    f"{time.time()}|{snapshot['net_liquidation']}|{snapshot['available_funds']}|{snapshot['gross_position_value']}|{snapshot['unrealized_pnl']}"
                )
        except Exception:
            pass

        return snapshot
    except Exception as e:
        logger.error(f"获取账户快照失败: {e}")
        return None


def get_positions_cached(account_id: str, ttl_seconds: int = 30) -> list[dict[str, Any]]:
    """获取持仓（带缓存）。使用 positions() + accountSummary 组合获取完整数据。

    Args:
        account_id: 账户 ID
        ttl_seconds: 缓存时间（秒）

    Returns:
        持仓列表
    """
    from libs.settings import get_settings

    settings = get_settings()

    try:
        ib, _ = get_ibkr_connection(
            host=settings.ibkr_gateway_host,
            port=settings.ibkr_gateway_port_auto,
        )

        def _safe_float(value: Any) -> float:
            try:
                if value is None:
                    return 0.0
                return float(value)
            except Exception:
                return 0.0

        result: list[dict] = []

        try:
            portfolio_items = [
                p for p in ib.portfolio() if getattr(p, "account", None) == account_id
            ]
            for item in portfolio_items:
                if not item.contract:
                    continue
                quantity = _safe_float(getattr(item, "position", 0.0))
                market_price = _safe_float(getattr(item, "marketPrice", 0.0))
                market_value = _safe_float(getattr(item, "marketValue", 0.0))
                avg_cost = _safe_float(getattr(item, "averageCost", 0.0))

                if market_price <= 0 and quantity != 0 and market_value != 0:
                    market_price = market_value / quantity
                if market_value == 0 and market_price > 0 and quantity != 0:
                    market_value = market_price * quantity

                unrealized_pnl = _safe_float(getattr(item, "unrealizedPNL", 0.0))
                if unrealized_pnl == 0 and market_value != 0 and avg_cost != 0 and quantity != 0:
                    unrealized_pnl = market_value - (avg_cost * quantity)

                result.append(
                    {
                        "symbol": item.contract.symbol,
                        "quantity": quantity,
                        "avg_cost": avg_cost,
                        "market_price": market_price,
                        "market_value": market_value,
                        "unrealized_pnl": unrealized_pnl,
                        "asset_class": item.contract.secType,
                        "exchange": item.contract.exchange,
                        "currency": item.contract.currency,
                        "conid": item.contract.conId,
                    }
                )
            if result:
                return result
        except Exception as e:
            logger.warning(f"portfolio 路径失败，回退 positions: {e}")

        summary = ib.accountSummary(account_id)
        summary_data = {item.tag: item.value for item in summary}
        total_market_value = float(summary_data.get("GrossPositionValue", 0) or 0)
        total_unrealized_pnl = float(summary_data.get("UnrealizedPnL", 0) or 0)

        positions = ib.positions(account=account_id)
        cost_total = 0.0
        for pos in positions:
            if not pos.contract:
                continue
            qty = float(pos.position)
            avg_cost = float(pos.avgCost) if pos.avgCost else 0.0
            cost_total += qty * avg_cost

        for pos in positions:
            if not pos.contract:
                continue
            qty = float(pos.position)
            avg_cost = float(pos.avgCost) if pos.avgCost else 0.0
            cost_notional = qty * avg_cost
            weight = (cost_notional / cost_total) if cost_total > 0 else 0.0
            market_value = total_market_value * weight if total_market_value > 0 else cost_notional
            market_price = (market_value / qty) if qty else 0.0
            unrealized_pnl = (
                total_unrealized_pnl * weight
                if total_unrealized_pnl != 0
                else (market_price - avg_cost) * qty
            )
            result.append(
                {
                    "symbol": pos.contract.symbol,
                    "quantity": qty,
                    "avg_cost": avg_cost,
                    "market_price": market_price,
                    "market_value": market_value,
                    "unrealized_pnl": unrealized_pnl,
                    "asset_class": pos.contract.secType,
                    "exchange": pos.contract.exchange,
                    "currency": pos.contract.currency,
                    "conid": pos.contract.conId,
                }
            )

        return result
    except Exception as e:
        logger.error(f"获取持仓失败: {e}")
        return []


def get_open_orders_cached(account_id: str, ttl_seconds: int = 15) -> list[dict[str, Any]]:
    import json
    import os
    import time

    cache_file = f"/tmp/ibkr_orders_{account_id}.json"

    try:
        if os.path.exists(cache_file):
            with open(cache_file, encoding="utf-8") as f:
                payload = json.load(f)
            if time.time() - float(payload.get("ts", 0)) < ttl_seconds:
                cached_rows = payload.get("rows", [])
                if isinstance(cached_rows, list):
                    return [row for row in cached_rows if isinstance(row, dict)]
    except Exception:
        pass

    from libs.settings import get_settings

    settings = get_settings()

    try:
        ib, _ = get_ibkr_connection(
            host=settings.ibkr_gateway_host,
            port=settings.ibkr_gateway_port_auto,
            client_id=0,
        )

        try:
            ib.reqAllOpenOrders()
        except Exception:
            pass
        try:
            ib.reqOpenOrders()
        except Exception:
            pass

        ib.sleep(0.3)
        trades = ib.openTrades()

        rows: list[dict[str, Any]] = []
        for trade in trades:
            order = getattr(trade, "order", None)
            contract = getattr(trade, "contract", None)
            status_obj = getattr(trade, "orderStatus", None)
            if not order or not contract:
                continue

            order_account = getattr(order, "account", None)
            if account_id and order_account and str(order_account) != str(account_id):
                continue

            status = str(getattr(status_obj, "status", "")).lower()
            if status in {"filled", "cancelled", "inactive", "api cancelled"}:
                continue

            rows.append(
                {
                    "order_id": str(getattr(order, "orderId", "")) or "N/A",
                    "symbol": getattr(contract, "symbol", "unknown"),
                    "side": str(getattr(order, "action", "")).upper() or "N/A",
                    "price": float(getattr(order, "lmtPrice", 0.0) or 0.0),
                    "quantity": float(getattr(order, "totalQuantity", 0.0) or 0.0),
                    "filled": float(getattr(status_obj, "filled", 0.0) or 0.0),
                    "status": getattr(status_obj, "status", "Submitted") or "Submitted",
                }
            )

        try:
            with open(cache_file, "w", encoding="utf-8") as f:
                json.dump({"ts": time.time(), "rows": rows}, f, ensure_ascii=True)
        except Exception:
            pass

        return rows
    except Exception as e:
        logger.error(f"获取活跃订单失败: {e}")
        return []


def get_market_price(symbol: str) -> float | None:
    """获取实时市价（优先使用 IBKR，失败则用 yfinance）。

    Args:
        symbol: 股票代码

    Returns:
        市价，如果获取失败返回 None
    """
    from libs.settings import get_settings

    settings = get_settings()

    try:
        ib, _ = get_ibkr_connection(
            host=settings.ibkr_gateway_host,
            port=settings.ibkr_gateway_port_auto,
        )

        from ib_async import Stock

        contract = Stock(symbol, "SMART", "USD")
        ib.qualifyContracts(contract)
        ticker = ib.reqMktData(contract, "", False, False)

        import time

        for _ in range(10):
            ib.sleep(0.1)
            if ticker.marketPrice():
                ib.cancelMktData(contract)
                return float(ticker.marketPrice())

        ib.cancelMktData(contract)
    except Exception as e:
        logger.warning(f"IBKR 获取市价失败: {e}")

    try:
        import yfinance as yf

        ticker = yf.Ticker(symbol)
        info = ticker.info
        price = info.get("currentPrice") or info.get("regularMarketPrice")
        if price:
            return float(price)
    except Exception as e:
        logger.warning(f"yfinance 获取市价失败: {e}")

    return None
