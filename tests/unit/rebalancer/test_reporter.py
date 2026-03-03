"""周报生成器单元测试。"""

from libs.rebalancer.reporter import render_weekly_report


def test_render_weekly_report_contains_core_sections():
    """报告包含核心区段。"""
    md = render_weekly_report(
        date="2026-03-03",
        trend="on",
        drawdown="D15",
        insurance="normal",
        target_weights={"QQQ": 0.65, "SPY": 0.25, "SGOV": 0.10},
        orders_count=2,
    )
    assert "# Rebalance Weekly Report" in md
    assert "Trend: on" in md
    assert "Orders: 2" in md
    assert "QQQ" in md
