"""调仓订单生成与执行骨架。"""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from libs.schemas.execution import OrderIntent


def generate_orders(
    account_id: str, current_positions: dict[str, int], target_shares: dict[str, int]
) -> list[OrderIntent]:
    """根据当前持仓与目标股数生成调仓订单列表。"""
    orders: list[OrderIntent] = []
    for symbol in sorted(set(current_positions) | set(target_shares)):
        delta = target_shares.get(symbol, 0) - current_positions.get(symbol, 0)
        if delta == 0:
            continue
        orders.append(
            OrderIntent(
                intent_id=uuid4(),
                created_at=datetime.now(timezone.utc),
                account_id=account_id,
                symbol=symbol,
                side="buy" if delta > 0 else "sell",
                order_type="MKT",
                tif="DAY",
                quantity=abs(delta),
                status="proposed",
            )
        )
    return orders
