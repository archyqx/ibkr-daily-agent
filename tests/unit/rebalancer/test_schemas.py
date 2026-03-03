"""调仓 schema 单元测试。"""

from libs.rebalancer.schemas import (
    DrawdownLevel,
    FxConfig,
    InsuranceMode,
    RebalanceConfig,
    RebalanceState,
    TrendState,
)


def test_rebalance_config_defaults():
    """默认配置值正确。"""
    cfg = RebalanceConfig()
    assert cfg.rebalance_threshold == 0.08
    assert cfg.fx.usdcny_low == 6.9
    assert cfg.fx.usdcny_high == 7.4
    assert cfg.fx.commission_rate == 0.001
    assert cfg.fx.commission_fixed == 2.0


def test_fx_config_defaults():
    """换汇配置默认值正确。"""
    fx = FxConfig()
    assert fx.usdcny_low == 6.9
    assert fx.usdcny_high == 7.4
    assert fx.tranche_ratio == 0.25
    assert fx.commission_rate == 0.001
    assert fx.commission_fixed == 2.0


def test_symbol_mapping_default():
    """默认标的映射正确。"""
    cfg = RebalanceConfig()
    assert cfg.symbol_mapping["qqq_etf"] == "QQQM"
    assert cfg.symbol_mapping["spy_etf"] == "SPY"
    assert cfg.symbol_mapping["cash_etf"] == "SGOV"


def test_resolve_symbol():
    """逻辑名转换实际交易代码。"""
    cfg = RebalanceConfig()
    assert cfg.resolve_symbol("qqq_etf") == "QQQM"
    assert cfg.resolve_symbol("unknown") == "unknown"


def test_resolve_weights():
    """权重逻辑名转换实际交易代码。"""
    cfg = RebalanceConfig()
    weights = {"qqq_etf": 0.65, "spy_etf": 0.25, "cash_etf": 0.10}
    resolved = cfg.resolve_weights(weights)
    assert resolved["QQQM"] == 0.65
    assert resolved["SPY"] == 0.25
    assert resolved["SGOV"] == 0.10


def test_rebalance_state_init():
    """状态初始化正确。"""
    state = RebalanceState(trend=TrendState.ON)
    assert state.drawdown == DrawdownLevel.NONE
    assert state.insurance == InsuranceMode.NORMAL
