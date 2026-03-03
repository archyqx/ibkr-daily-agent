"""调仓执行器单元测试。"""

from libs.rebalancer.executor import generate_orders


def test_generate_orders_from_position_delta():
    """根据持仓差异生成订单。"""
    current = {"QQQ": 100, "SPY": 50, "SGOV": 20}
    target = {"QQQ": 110, "SPY": 40, "SGOV": 20}
    orders = generate_orders("paper-001", current, target)
    assert len(orders) == 2
    assert {o.symbol for o in orders} == {"QQQ", "SPY"}


def test_generate_orders_buy_direction():
    """增仓方向为 buy。"""
    orders = generate_orders("paper-001", {"QQQ": 100}, {"QQQ": 110})
    assert orders[0].side == "buy"
    assert orders[0].quantity == 10


def test_generate_orders_sell_direction():
    """减仓方向为 sell。"""
    orders = generate_orders("paper-001", {"SPY": 50}, {"SPY": 40})
    assert orders[0].side == "sell"
    assert orders[0].quantity == 10


def test_generate_orders_no_change():
    """无变化不生成订单。"""
    orders = generate_orders("paper-001", {"QQQ": 100}, {"QQQ": 100})
    assert orders == []
