"""风控 — 软保险丝权重调整。"""

from __future__ import annotations


def apply_soft_circuit_breaker(
    weights: dict[str, float], enabled: bool, step: float = 0.05
) -> dict[str, float]:
    """软保险丝：减少 QQQ 仓位，增加 SGOV 仓位，保持权重归一。"""
    if not enabled:
        return dict(weights)
    adjusted = dict(weights)
    adjusted["QQQ"] = max(adjusted.get("QQQ", 0.0) - step, 0.0)
    adjusted["SGOV"] = min(adjusted.get("SGOV", 0.0) + step, 1.0)
    total = sum(adjusted.values())
    if total <= 0:
        return adjusted
    return {k: v / total for k, v in adjusted.items()}
