"""仓位计算器单元测试。"""

from libs.rebalancer.position_calculator import calculate_target_shares, needs_rebalance


def test_calculate_target_shares_round_down():
    """目标股数向下取整。"""
    nav = 100_000
    weights = {"QQQ": 0.6, "SPY": 0.3, "SGOV": 0.1}
    prices = {"QQQ": 400.0, "SPY": 500.0, "SGOV": 100.0}
    shares = calculate_target_shares(nav, weights, prices)
    assert shares == {"QQQ": 150, "SPY": 60, "SGOV": 100}


def test_needs_rebalance_true_when_any_deviation_over_threshold():
    """偏离超过阈值触发再平衡。"""
    current = {"QQQ": 0.70, "SPY": 0.20, "SGOV": 0.10}
    target = {"QQQ": 0.60, "SPY": 0.30, "SGOV": 0.10}
    assert needs_rebalance(current, target, threshold=0.08) is True


def test_needs_rebalance_false_when_within_threshold():
    """偏离在阈值内不触发。"""
    current = {"QQQ": 0.64, "SPY": 0.26, "SGOV": 0.10}
    target = {"QQQ": 0.65, "SPY": 0.25, "SGOV": 0.10}
    assert needs_rebalance(current, target, threshold=0.08) is False
