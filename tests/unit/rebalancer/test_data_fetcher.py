"""数据采集器单元测试。"""

from libs.rebalancer.data_fetcher import RebalanceDataFetcher


def test_ma200_calculation_from_closes():
    """MA200 计算正确。"""
    closes = [100.0] * 199 + [120.0]
    ma = RebalanceDataFetcher.calculate_ma200(closes)
    assert round(ma, 2) == 100.10


def test_get_usdcny_fallback_range():
    """汇率标准化在合理范围。"""
    rate = RebalanceDataFetcher.normalize_fx_rate(7.12)
    assert 6.0 < rate < 8.5
