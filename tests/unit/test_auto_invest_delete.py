"""定投计划删除功能测试。"""

import pytest
from uuid import uuid4
from datetime import date, datetime, timezone

from libs.rebalancer.auto_invest import (
    AutoInvestPlanner,
    InvestFrequency,
    InvestStatus,
    InvestPlan,
)


class TestDeletePlan:
    """测试定投计划删除功能。"""

    def setup_method(self):
        """每个测试前的准备。"""
        self.planner = AutoInvestPlanner()

    def test_delete_non_active_plan(self):
        """测试删除非运行中计划。"""
        # 创建计划
        plan = self.planner.create_plan(
            name="测试计划",
            symbol="QQQ",
            amount_usd=1000.0,
            frequency=InvestFrequency.WEEKLY,
            start_date=date.today(),
        )
        
        # 暂停计划（变为非 active 状态）
        self.planner.pause_plan(plan.plan_id)
        
        # 删除计划
        result = self.planner.delete_plan(plan.plan_id, force=False)
        
        # 验证删除成功
        assert result is True
        assert self.planner.get_plan(plan.plan_id) is None

    def test_delete_active_plan_without_force(self):
        """测试删除运行中计划（不强制）应该抛出异常。"""
        # 创建计划（默认为 active 状态）
        plan = self.planner.create_plan(
            name="运行中计划",
            symbol="SPY",
            amount_usd=500.0,
            frequency=InvestFrequency.MONTHLY,
            start_date=date.today(),
        )
        
        # 尝试删除（不强制）应该抛出异常
        with pytest.raises(ValueError) as exc_info:
            self.planner.delete_plan(plan.plan_id, force=False)
        
        # 验证异常消息
        assert "正在运行中" in str(exc_info.value)
        assert "force=True" in str(exc_info.value)
        
        # 验证计划仍然存在
        assert self.planner.get_plan(plan.plan_id) is not None

    def test_delete_active_plan_with_force(self):
        """测试强制删除运行中计划。"""
        # 创建计划
        plan = self.planner.create_plan(
            name="强制删除计划",
            symbol="AAPL",
            amount_usd=2000.0,
            frequency=InvestFrequency.BIWEEKLY,
            start_date=date.today(),
        )
        
        # 强制删除
        result = self.planner.delete_plan(plan.plan_id, force=True)
        
        # 验证删除成功
        assert result is True
        assert self.planner.get_plan(plan.plan_id) is None

    def test_delete_nonexistent_plan(self):
        """测试删除不存在的计划。"""
        # 删除不存在的计划
        result = self.planner.delete_plan(uuid4(), force=False)
        
        # 验证返回 False
        assert result is False

    def test_delete_plan_preserves_other_plans(self):
        """测试删除计划不影响其他计划。"""
        # 清理所有现有计划（避免其他测试的影响）
        all_plans = self.planner.list_plans()
        for plan in all_plans:
            self.planner.pause_plan(plan.plan_id)
            self.planner.delete_plan(plan.plan_id, force=True)
        
        # 创建多个计划
        plan1 = self.planner.create_plan(
            name="计划 1",
            symbol="QQQ",
            amount_usd=1000.0,
            frequency=InvestFrequency.WEEKLY,
            start_date=date.today(),
        )
        
        plan2 = self.planner.create_plan(
            name="计划 2",
            symbol="SPY",
            amount_usd=500.0,
            frequency=InvestFrequency.MONTHLY,
            start_date=date.today(),
        )
        
        # 删除计划 1
        self.planner.pause_plan(plan1.plan_id)
        self.planner.delete_plan(plan1.plan_id, force=False)
        
        # 验证计划 2 仍然存在
        assert self.planner.get_plan(plan2.plan_id) is not None
        
        # 验证计划列表中只有计划 2
        plans = self.planner.list_plans()
        assert len(plans) == 1
        assert plans[0].plan_id == plan2.plan_id


class TestPortfolioTracker:
    """测试组合追踪器功能。"""

    def test_initialization(self):
        """测试初始化。"""
        from libs.rebalancer.portfolio_tracker import PortfolioTracker
        
        tracker = PortfolioTracker(initial_nav=100000.0)
        
        assert tracker.current_nav == 100000.0
        assert tracker.peak_nav == 100000.0
        assert tracker.get_current_drawdown() == 0.0

    def test_update_increases_peak(self):
        """测试更新时峰值增加。"""
        from libs.rebalancer.portfolio_tracker import PortfolioTracker
        
        tracker = PortfolioTracker(initial_nav=100000.0)
        
        # 更新净值增加
        tracker.update(110000.0)
        
        assert tracker.peak_nav == 110000.0
        assert tracker.current_nav == 110000.0
        assert tracker.get_current_drawdown() == 0.0

    def test_update_creates_drawdown(self):
        """测试更新时产生回撤。"""
        from libs.rebalancer.portfolio_tracker import PortfolioTracker
        
        tracker = PortfolioTracker(initial_nav=100000.0)
        
        # 先增加
        tracker.update(110000.0)
        
        # 再减少
        tracker.update(100000.0)
        
        # 验证回撤计算（0~1 体系）
        expected_dd = (110000.0 - 100000.0) / 110000.0
        assert abs(tracker.get_current_drawdown() - expected_dd) < 0.001

    def test_max_drawdown_tracking(self):
        """测试最大回撤追踪。"""
        from libs.rebalancer.portfolio_tracker import PortfolioTracker
        
        tracker = PortfolioTracker(initial_nav=100000.0)
        
        # 先上涨
        tracker.update(120000.0)
        
        # 下跌到 100000
        tracker.update(100000.0)
        
        # 反弹到 110000
        tracker.update(110000.0)
        
        # 再下跌到 90000
        tracker.update(90000.0)
        
        # 最大回撤应该是从 120000 到 90000
        expected_max_dd = (120000.0 - 90000.0) / 120000.0
        assert abs(tracker.max_drawdown - expected_max_dd) < 0.001

    def test_get_statistics(self):
        """测试获取统计信息。"""
        from libs.rebalancer.portfolio_tracker import PortfolioTracker
        
        tracker = PortfolioTracker(initial_nav=100000.0)
        tracker.update(110000.0)
        tracker.update(100000.0)
        
        stats = tracker.get_statistics()
        
        assert stats["current_nav"] == 100000.0
        assert stats["peak_nav"] == 110000.0
        assert stats["current_drawdown"] > 0.0
        assert stats["max_drawdown"] > 0.0
        assert stats["total_records"] == 3


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
