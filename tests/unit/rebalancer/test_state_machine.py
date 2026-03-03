"""状态机单元测试。"""

from libs.rebalancer.schemas import DrawdownLevel, InsuranceMode, TrendState
from libs.rebalancer.state_machine import RebalanceStateMachine


def test_update_trend_on_and_off():
    """趋势切换：双指数在 MA200 上方为 ON。"""
    sm = RebalanceStateMachine.from_yaml("configs/rebalancer.yaml")
    assert sm.update_trend(510, 430, 500, 420) == TrendState.ON
    assert sm.update_trend(490, 410, 500, 420) == TrendState.OFF


def test_update_drawdown_levels():
    """回撤分档正确。"""
    sm = RebalanceStateMachine.from_yaml("configs/rebalancer.yaml")
    assert sm.update_drawdown(spy_peak=100, spy_current=84) == DrawdownLevel.D15
    assert sm.update_drawdown(spy_peak=100, spy_current=74) == DrawdownLevel.D25
    assert sm.update_drawdown(spy_peak=100, spy_current=64) == DrawdownLevel.D35
    assert sm.update_drawdown(spy_peak=100, spy_current=54) == DrawdownLevel.D45


def test_update_insurance_reduce_mode():
    """保险丝触发与解除。"""
    sm = RebalanceStateMachine.from_yaml("configs/rebalancer.yaml")
    assert sm.update_insurance(0.51) == InsuranceMode.REDUCE
    assert sm.update_insurance(0.20) == InsuranceMode.NORMAL


def test_get_target_weights_sum_to_one():
    """目标权重归一化。"""
    sm = RebalanceStateMachine.from_yaml("configs/rebalancer.yaml")
    weights = sm.get_target_weights(
        TrendState.ON, DrawdownLevel.D25, InsuranceMode.NORMAL
    )
    assert round(sum(weights.values()), 6) == 1.0
