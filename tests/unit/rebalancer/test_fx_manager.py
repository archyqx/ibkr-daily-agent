"""外汇管理单元测试。"""

from libs.rebalancer.fx_manager import calculate_fx_commission, plan_fx_tranches


def test_plan_fx_tranches_when_rate_in_band():
    plans = plan_fx_tranches(
        total_usd=10000, usdcny=7.1, low=6.9, high=7.4, tranche_ratio=0.25
    )
    assert len(plans) == 1
    assert plans[0] == 2500


def test_plan_fx_tranches_when_rate_outside_band():
    plans = plan_fx_tranches(
        total_usd=10000, usdcny=7.6, low=6.9, high=7.4, tranche_ratio=0.25
    )
    assert plans == []


def test_plan_fx_tranches_zero_amount():
    plans = plan_fx_tranches(
        total_usd=0, usdcny=7.1, low=6.9, high=7.4, tranche_ratio=0.25
    )
    assert plans == []


def test_calculate_fx_commission_default():
    result = calculate_fx_commission(10000)
    assert result.amount_usd == 10000
    assert result.commission_rate == 0.001
    assert result.commission_fixed == 2.0
    assert result.rate_fee == 10.0
    assert result.fixed_fee == 2.0
    assert result.total_fee == 12.0


def test_calculate_fx_commission_custom_rate():
    result = calculate_fx_commission(5000, commission_rate=0.002, commission_fixed=5.0)
    assert result.amount_usd == 5000
    assert result.commission_rate == 0.002
    assert result.commission_fixed == 5.0
    assert result.rate_fee == 10.0
    assert result.fixed_fee == 5.0
    assert result.total_fee == 15.0


def test_calculate_fx_commission_small_amount():
    result = calculate_fx_commission(100, commission_rate=0.001, commission_fixed=2.0)
    assert result.rate_fee == 0.1
    assert result.total_fee == 2.1
