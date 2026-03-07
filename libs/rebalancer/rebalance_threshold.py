"""调仓阈值计算模块 - 相对比例计算。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict


@dataclass
class ThresholdResult:
    """阈值计算结果。"""

    symbol: str
    target_weight: float  # 目标权重
    current_weight: float  # 当前权重
    threshold_pct: float  # 阈值百分比
    lower_bound: float  # 下限
    upper_bound: float  # 上限
    is_triggered: bool  # 是否触发调仓
    is_alert: bool  # 是否触发告警
    deviation_pct: float  # 偏离百分比


def calculate_relative_threshold(
    symbol: str,
    target_weight: float,
    current_weight: float,
    threshold_pct: float,
    alert_threshold_pct: float,
) -> ThresholdResult:
    """
    计算相对比例调仓阈值。

    Args:
        symbol: 标的代码
        target_weight: 目标仓位占比（如 0.06 表示 6%）
        current_weight: 当前仓位占比
        threshold_pct: 调仓阈值百分比（如 5 表示±5%）
        alert_threshold_pct: 告警阈值百分比（如 3.5 表示±3.5%）

    Returns:
        ThresholdResult: 阈值计算结果

    计算逻辑:
        - 下限 = target_weight × (1 - threshold_pct/100)
        - 上限 = target_weight × (1 + threshold_pct/100)
        - 偏离百分比 = (current_weight - target_weight) / target_weight × 100%

    示例:
        TLT 目标 6%，阈值±5%
        下限 = 0.06 × (1 - 0.05) = 0.057 (5.7%)
        上限 = 0.06 × (1 + 0.05) = 0.063 (6.3%)
        当前 6.5% → 偏离 = (0.065 - 0.06) / 0.06 = 8.33% → 触发调仓
    """
    # 计算上下限（相对比例）
    lower_bound = target_weight * (1 - threshold_pct / 100)
    upper_bound = target_weight * (1 + threshold_pct / 100)

    # 计算偏离百分比
    if target_weight > 0:
        deviation_pct = ((current_weight - target_weight) / target_weight) * 100
    else:
        deviation_pct = 0

    # 判断是否触发
    is_triggered = current_weight < lower_bound or current_weight > upper_bound
    is_alert = abs(deviation_pct) >= alert_threshold_pct

    return ThresholdResult(
        symbol=symbol,
        target_weight=target_weight,
        current_weight=current_weight,
        threshold_pct=threshold_pct,
        lower_bound=lower_bound,
        upper_bound=upper_bound,
        is_triggered=is_triggered,
        is_alert=is_alert,
        deviation_pct=deviation_pct,
    )


def check_portfolio_rebalance(
    holdings: Dict[str, float],
    targets: Dict[str, float],
    threshold_pct: float = 5.0,
    alert_threshold_pct: float = 3.5,
) -> list[ThresholdResult]:
    """
    检查整个投资组合是否需要调仓。

    Args:
        holdings: 当前持仓 {symbol: weight}
        targets: 目标持仓 {symbol: weight}
        threshold_pct: 调仓阈值
        alert_threshold_pct: 告警阈值

    Returns:
        list[ThresholdResult]: 所有标的的阈值检查结果

    示例:
        holdings = {"SPY": 0.16, "QQQ": 0.09, "TLT": 0.065}
        targets = {"SPY": 0.15, "QQQ": 0.09, "TLT": 0.06}
        threshold_pct = 5.0
        alert_threshold_pct = 3.5

        结果:
        - SPY: 偏离 +6.67% → 触发调仓（>5%）
        - QQQ: 偏离 0% → 正常
        - TLT: 偏离 +8.33% → 触发调仓（>5%）
    """
    results = []

    # 检查所有目标持仓
    all_symbols = set(targets.keys()) | set(holdings.keys())

    for symbol in all_symbols:
        target = targets.get(symbol, 0)
        current = holdings.get(symbol, 0)

        result = calculate_relative_threshold(
            symbol=symbol,
            target_weight=target,
            current_weight=current,
            threshold_pct=threshold_pct,
            alert_threshold_pct=alert_threshold_pct,
        )

        results.append(result)

    # 按偏离百分比排序
    results.sort(key=lambda x: abs(x.deviation_pct), reverse=True)

    return results


def generate_rebalance_suggestions(
    results: list[ThresholdResult],
) -> list[dict]:
    """
    生成调仓建议。

    Args:
        results: 阈值检查结果

    Returns:
        list[dict]: 调仓建议列表

    示例:
        [
            {
                "symbol": "TLT",
                "action": "sell",
                "reason": "当前仓位 6.5% 超出上限 6.3%",
                "deviation": 8.33,
                "priority": "high"
            }
        ]
    """
    suggestions = []

    for result in results:
        if result.is_triggered:
            action = "sell" if result.current_weight > result.upper_bound else "buy"
            priority = "high" if abs(result.deviation_pct) > 10 else "medium"

            if action == "sell":
                reason = f"当前仓位 {result.current_weight*100:.1f}% 超出上限 {result.upper_bound*100:.1f}%"
            else:
                reason = f"当前仓位 {result.current_weight*100:.1f}% 低于下限 {result.lower_bound*100:.1f}%"

            suggestions.append(
                {
                    "symbol": result.symbol,
                    "action": action,
                    "reason": reason,
                    "deviation_pct": result.deviation_pct,
                    "priority": priority,
                    "current_weight": result.current_weight,
                    "target_weight": result.target_weight,
                    "adjustment_needed": result.target_weight - result.current_weight,
                }
            )

    return suggestions
