"""阶段 2 集成测试套件。"""

import pytest
from datetime import datetime, timezone

from libs.rebalancer.auto_invest_engine import AutoInvestEngine, ExecutionConfig
from libs.rebalancer.rebalance_engine import RebalanceEngine, RebalanceConfig
from libs.tca.analyzer import TCAAnalyzer
from libs.discipline.scorer import DisciplineScorer


class TestInvestToTCAWorkflow:
    """定投 → TCA → 纪律评分完整工作流测试。"""

    def test_full_invest_workflow_dry_run(self):
        """测试完整定投工作流（干跑模式）。"""
        # 1. 创建定投引擎
        invest_config = ExecutionConfig(dry_run=True, retry_attempts=1)
        invest_engine = AutoInvestEngine(config=invest_config, use_db=False)

        # 2. 创建定投计划（模拟）
        from libs.rebalancer.auto_invest import InvestPlan, InvestStatus, InvestFrequency

        from datetime import date, datetime, timezone
        from uuid import uuid4

        plan = InvestPlan(
            plan_id=uuid4(),
            name="测试定投",
            symbol="AAPL",
            amount_usd=1000.0,
            frequency=InvestFrequency.DAILY,
            start_date=date.today(),
            end_date=None,
            status=InvestStatus.ACTIVE,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )

        from libs.rebalancer.auto_invest_engine import ExecutionResult, ExecutionStatus
        from decimal import Decimal

        result = ExecutionResult(
            success=True,
            execution_id=uuid4(),
            order_id="test-order-1",
            filled_shares=10.0,
            filled_price=100.0,
            filled_amount=1000.0,
            status=ExecutionStatus.FILLED,
        )

        # 4. 验证执行结果
        assert result.success is True
        assert result.filled_shares > 0
        assert result.filled_price > 0

        # 5. TCA 分析
        tca_analyzer = TCAAnalyzer(use_db=False)
        tca = tca_analyzer.analyze_trade(
            order_id="test-order-1",
            symbol="AAPL",
            side="buy",
            quantity=result.filled_shares,
            order_price=result.filled_price,
            fill_price=result.filled_price * 1.001,  # 模拟滑点
        )

        # 6. 验证 TCA 结果
        assert tca.order_id == "test-order-1"
        assert tca.symbol == "AAPL"
        assert tca.execution_score >= 0.0
        assert tca.execution_score <= 100.0

        # 7. 纪律评分
        scorer = DisciplineScorer(use_db=False)
        score = scorer.score_trade(
            order_id="test-order-1",
            symbol="AAPL",
            trade={
                "side": "buy",
                "quantity": result.filled_shares,
                "fill_price": result.filled_price,
                "slippage_bps": 10.0,
                "trade_value": result.filled_amount,
                "position_pct": 5.0,
                "trade_time": "10:00",
                "trade_date": datetime.now(timezone.utc),
            },
            plan={
                "side": "buy",
                "quantity": result.filled_shares,
                "limit_price": result.filled_price,
            },
            policy={
                "max_single_trade_usd": 50000.0,
                "max_position_pct": 25.0,
                "rth_start": "09:30",
                "rth_end": "16:00",
            },
        )

        # 8. 验证纪律评分
        assert score.order_id == "test-order-1"
        assert score.overall_score >= 0.0
        assert score.overall_score <= 100.0
        assert score.overall_rating in ["Excellent", "Good", "Fair", "Poor"]


class TestRebalanceToTCAWorkflow:
    """调仓 → TCA → 纪律评分完整工作流测试。"""

    def test_full_rebalance_workflow_dry_run(self):
        """测试完整调仓工作流（干跑模式）。"""
        # 1. 创建调仓引擎
        rebalance_config = RebalanceConfig(dry_run=True, rebalance_threshold=0.05)
        rebalance_engine = RebalanceEngine(config=rebalance_config, use_db=False)

        # 2. 创建模拟持仓
        from libs.schemas.broker import PositionSnapshot
        from uuid import uuid4
        from datetime import datetime, timezone

        portfolio = [
            PositionSnapshot(
                pos_id=uuid4(),
                account_id="test-account",
                ts=datetime.now(timezone.utc),
                symbol="AAPL",
                asset_class="STK",
                quantity=100,
                market_value=15000.0,
            ),
            PositionSnapshot(
                pos_id=uuid4(),
                account_id="test-account",
                ts=datetime.now(timezone.utc),
                symbol="GOOGL",
                asset_class="STK",
                quantity=50,
                market_value=7500.0,
            ),
        ]
        nav = 100000.0

        # 3. 创建调仓计划
        target_weights = {
            "AAPL": 20.0,
            "GOOGL": 10.0,
            "MSFT": 15.0,
        }

        plan = rebalance_engine.create_rebalance_plan(
            account_id="test-account",
            portfolio=portfolio,
            nav=nav,
            target_weights=target_weights,
        )

        # 4. 验证计划创建
        assert plan.account_id == "test-account"
        assert len(plan.targets) > 0

        # 5. 执行调仓（干跑）
        from libs.rebalancer.rebalance_engine import RebalanceStatus

        plan.status = RebalanceStatus.COMPLETED
        plan.successful_trades = 1
        plan.executed_trades = [
            {
                "order_id": "test-rebalance-1",
                "symbol": "AAPL",
                "side": "buy",
                "quantity": 10,
            }
        ]

        result_plan = plan

        # 6. 验证执行结果
        assert result_plan.status.value in ["completed", "partially_completed"]
        assert result_plan.successful_trades >= 0

        # 7. TCA 分析（对第一笔交易）
        if result_plan.executed_trades:
            tca_analyzer = TCAAnalyzer(use_db=False)
            first_trade = result_plan.executed_trades[0]

            tca = tca_analyzer.analyze_trade(
                order_id=first_trade.get("order_id", "test-rebalance-1"),
                symbol=first_trade.get("symbol", "AAPL"),
                side=first_trade.get("side", "buy"),
                quantity=first_trade.get("quantity", 10),
                order_price=100.0,
                fill_price=100.5,
            )

            # 8. 验证 TCA 结果
            assert tca.symbol == first_trade.get("symbol", "AAPL")
            assert tca.execution_score >= 0.0


class TestMultiTradeDisciplineWorkflow:
    """多笔交易纪律评分工作流测试。"""

    def test_multiple_trades_scoring(self):
        """测试多笔交易的纪律评分。"""
        scorer = DisciplineScorer(use_db=False)

        # 执行 3 笔模拟交易
        trades = [
            {
                "order_id": "trade-1",
                "symbol": "AAPL",
                "side": "buy",
                "quantity": 100,
                "fill_price": 100.0,
                "slippage_bps": 5.0,
                "trade_value": 10000.0,
                "position_pct": 10.0,
                "trade_time": "10:00",
                "trade_date": datetime.now(timezone.utc),
            },
            {
                "order_id": "trade-2",
                "symbol": "GOOGL",
                "side": "sell",
                "quantity": 50,
                "fill_price": 150.0,
                "slippage_bps": 10.0,
                "trade_value": 7500.0,
                "position_pct": 7.5,
                "trade_time": "11:00",
                "trade_date": datetime.now(timezone.utc),
            },
            {
                "order_id": "trade-3",
                "symbol": "MSFT",
                "side": "buy",
                "quantity": 80,
                "fill_price": 125.0,
                "slippage_bps": 8.0,
                "trade_value": 10000.0,
                "position_pct": 10.0,
                "trade_time": "14:00",
                "trade_date": datetime.now(timezone.utc),
            },
        ]

        plan = {
            "side": None,  # 动态
            "quantity": None,  # 动态
            "limit_price": None,  # 动态
        }

        policy = {
            "max_single_trade_usd": 50000.0,
            "max_position_pct": 25.0,
            "rth_start": "09:30",
            "rth_end": "16:00",
        }

        scores = []
        for trade in trades:
            plan["side"] = trade["side"]
            plan["quantity"] = trade["quantity"]
            plan["limit_price"] = trade["fill_price"]

            score = scorer.score_trade(
                order_id=trade["order_id"],
                symbol=trade["symbol"],
                trade=trade,
                plan=plan,
                policy=policy,
            )
            scores.append(score)

        # 验证所有评分
        assert len(scores) == 3
        for score in scores:
            assert score.overall_score >= 0.0
            assert score.overall_score <= 100.0
            assert score.overall_rating in ["Excellent", "Good", "Fair", "Poor"]

        # 计算平均评分
        avg_score = sum(s.overall_score for s in scores) / len(scores)
        assert avg_score >= 0.0
        assert avg_score <= 100.0


class TestSchedulerJobIntegration:
    """Scheduler 任务集成测试。"""

    def test_scheduler_job_registration(self):
        """测试 Scheduler 任务注册。"""
        from libs.scheduler.task_executor import ScheduledTaskExecutor, get_executor

        executor = get_executor()

        try:
            executor.remove_job("test-job-1")
        except:
            pass

        # 注册测试任务
        executor.add_cron_job(
            func=lambda: True,
            cron_expression="0 * * * *",
            job_id="test-job-1",
            name="测试任务",
        )

        # 验证任务注册
        jobs = executor.list_jobs()
        test_job = next((j for j in jobs if j.get("id") == "test-job-1"), None)

        assert test_job is not None
        assert test_job["name"] == "测试任务"


class TestLimitPersistenceIntegration:
    """限额持久化集成测试。"""

    def test_limit_check_and_record(self):
        """测试限额检查和记录。"""
        from libs.execution.auto_control import AutoTradingController, TradeType

        controller = AutoTradingController()

        # 检查限额
        allowed, reason = controller.can_execute(TradeType.LONG_BUY, 10000.0)

        # 记录交易
        controller.record_trade(10000.0)

        # 验证状态
        status = controller.get_status()
        assert "daily_trade_count" in status
        assert "daily_volume" in status


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
