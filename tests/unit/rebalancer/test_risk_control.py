"""风控单元测试。"""

from libs.rebalancer.risk_control import apply_soft_circuit_breaker


def test_apply_soft_circuit_breaker_reduces_qqq_adds_sgov():
    """保险丝启用时减 QQQ 加 SGOV。"""
    weights = {"QQQ": 0.6, "SPY": 0.2, "SGOV": 0.2}
    adjusted = apply_soft_circuit_breaker(weights, enabled=True, step=0.05)
    assert round(adjusted["QQQ"], 4) == round(0.55 / 1.0, 4)
    assert adjusted["QQQ"] < 0.6


def test_apply_soft_circuit_breaker_disabled():
    """保险丝未启用时不调整。"""
    weights = {"QQQ": 0.6, "SPY": 0.2, "SGOV": 0.2}
    adjusted = apply_soft_circuit_breaker(weights, enabled=False)
    assert adjusted == weights
