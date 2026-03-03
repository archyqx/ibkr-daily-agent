"""状态机单元测试。"""

from libs.rebalancer.schemas import DrawdownLevel, InsuranceMode, TrendState
from libs.rebalancer.state_machine import RebalanceStateMachine


def test_update_trend_on_and_off():
    sm = RebalanceStateMachine.from_yaml("configs/rebalancer.yaml")
    assert sm.update_trend(510, 430, 500, 420) == TrendState.ON
    assert sm.update_trend(490, 410, 500, 420) == TrendState.OFF


def test_update_drawdown_levels():
    sm = RebalanceStateMachine.from_yaml("configs/rebalancer.yaml")
    assert sm.update_drawdown(spy_peak=100, spy_current=84) == DrawdownLevel.D15
    assert sm.update_drawdown(spy_peak=100, spy_current=74) == DrawdownLevel.D25
    assert sm.update_drawdown(spy_peak=100, spy_current=64) == DrawdownLevel.D35
    assert sm.update_drawdown(spy_peak=100, spy_current=54) == DrawdownLevel.D45


def test_update_insurance_reduce_mode():
    sm = RebalanceStateMachine.from_yaml("configs/rebalancer.yaml")
    assert sm.update_insurance(0.51) == InsuranceMode.REDUCE
    assert sm.update_insurance(0.20) == InsuranceMode.NORMAL


def test_get_target_weights_sum_to_one():
    sm = RebalanceStateMachine.from_yaml("configs/rebalancer.yaml")
    weights = sm.get_target_weights(
        TrendState.ON, DrawdownLevel.D25, InsuranceMode.NORMAL
    )
    assert round(sum(weights.values()), 6) == 1.0


def test_get_target_weights_uses_logical_names():
    sm = RebalanceStateMachine.from_yaml("configs/rebalancer.yaml")
    weights = sm.get_target_weights(
        TrendState.ON, DrawdownLevel.NONE, InsuranceMode.NORMAL
    )
    assert "qqq_etf" in weights
    assert "spy_etf" in weights
    assert "cash_etf" in weights


def test_get_target_weights_resolved_returns_actual_symbols():
    sm = RebalanceStateMachine.from_yaml("configs/rebalancer.yaml")
    weights = sm.get_target_weights_resolved(
        TrendState.ON, DrawdownLevel.NONE, InsuranceMode.NORMAL
    )
    assert "QQQM" in weights
    assert "SPY" in weights
    assert "SGOV" in weights


def test_symbol_mapping_from_config():
    sm = RebalanceStateMachine.from_yaml("configs/rebalancer.yaml")
    assert sm.config.symbol_mapping["qqq_etf"] == "QQQM"
    assert sm.config.symbol_mapping["spy_etf"] == "SPY"
    assert sm.config.symbol_mapping["cash_etf"] == "SGOV"


def test_fx_config_loaded():
    sm = RebalanceStateMachine.from_yaml("configs/rebalancer.yaml")
    assert sm.config.fx.commission_rate == 0.001
    assert sm.config.fx.commission_fixed == 2.0
