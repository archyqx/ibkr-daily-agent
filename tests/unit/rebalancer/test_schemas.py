"""调仓 schema 单元测试。"""

from libs.rebalancer.schemas import (
    DrawdownLevel,
    InsuranceMode,
    RebalanceConfig,
    RebalanceState,
    TrendState,
)


def test_rebalance_config_defaults():
    """默认配置值正确。"""
    cfg = RebalanceConfig()
    assert cfg.rebalance_threshold == 0.08
    assert cfg.fx_usdcny_low == 6.9
    assert cfg.fx_usdcny_high == 7.4


def test_rebalance_state_init():
    """状态初始化正确。"""
    state = RebalanceState(trend=TrendState.ON)
    assert state.drawdown == DrawdownLevel.NONE
    assert state.insurance == InsuranceMode.NORMAL
