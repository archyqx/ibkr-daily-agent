"""周度调仓报告生成器。"""

from __future__ import annotations


def render_weekly_report(
    date: str,
    trend: str,
    drawdown: str,
    insurance: str,
    target_weights: dict[str, float],
    orders_count: int,
) -> str:
    """生成 Markdown 格式周度调仓报告。"""
    lines = [
        "# Rebalance Weekly Report",
        f"Date: {date}",
        f"Trend: {trend}",
        f"Drawdown: {drawdown}",
        f"Insurance: {insurance}",
        f"Orders: {orders_count}",
        "## Target Weights",
    ]
    for symbol, weight in target_weights.items():
        lines.append(f"- {symbol}: {weight:.2%}")
    return "\n".join(lines) + "\n"
