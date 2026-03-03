"""外汇管理单元测试。"""

from libs.rebalancer.fx_manager import plan_fx_tranches


def test_plan_fx_tranches_when_rate_in_band():
    """汇率在区间内生成换汇计划。"""
    plans = plan_fx_tranches(
        total_usd=10000, usdcny=7.1, low=6.9, high=7.4, tranche_ratio=0.25
    )
    assert len(plans) == 1
    assert plans[0] == 2500


def test_plan_fx_tranches_when_rate_outside_band():
    """汇率在区间外不换汇。"""
    plans = plan_fx_tranches(
        total_usd=10000, usdcny=7.6, low=6.9, high=7.4, tranche_ratio=0.25
    )
    assert plans == []


def test_plan_fx_tranches_zero_amount():
    """总额为零不换汇。"""
    plans = plan_fx_tranches(
        total_usd=0, usdcny=7.1, low=6.9, high=7.4, tranche_ratio=0.25
    )
    assert plans == []
