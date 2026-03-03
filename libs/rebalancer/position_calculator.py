"""仓位计算器 — 目标股数与再平衡触发判定。"""

from __future__ import annotations

import math


def calculate_target_shares(
    nav: float, target_weights: dict[str, float], prices: dict[str, float]
) -> dict[str, int]:
    """根据 NAV、目标权重和价格计算目标持仓股数（向下取整）。"""
    if nav <= 0:
        raise ValueError("NAV 必须为正数")
    result: dict[str, int] = {}
    for symbol, weight in target_weights.items():
        price = prices[symbol]
        if price <= 0:
            raise ValueError(f"{symbol} 价格无效")
        result[symbol] = math.floor((nav * weight) / price)
    return result


def needs_rebalance(
    current_weights: dict[str, float],
    target_weights: dict[str, float],
    threshold: float = 0.08,
) -> bool:
    """任一资产权重偏离超过阈值即触发再平衡。"""
    universe = set(current_weights) | set(target_weights)
    return any(
        abs(current_weights.get(s, 0.0) - target_weights.get(s, 0.0)) >= threshold
        for s in universe
    )
