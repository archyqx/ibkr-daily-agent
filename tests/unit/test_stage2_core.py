"""阶段 2 核心功能单元测试套件。"""

import pytest
from datetime import date, datetime, timezone
from uuid import uuid4

# 导入被测试模块
from libs.rebalancer.auto_invest_engine import (
    AutoInvestEngine,
    ExecutionConfig,
    ExecutionStatus,
)
from libs.rebalancer.rebalance_engine import (
    RebalanceEngine,
    RebalanceConfig,
    RebalanceFrequency,
)
from libs.tca.analyzer import TCAAnalyzer
from libs.discipline.scorer import DisciplineScorer


class TestAutoInvestEngine:
    """定投执行引擎测试。"""

    def test_engine_initialization(self):
        """测试引擎初始化。"""
        config = ExecutionConfig(dry_run=True)
        engine = AutoInvestEngine(config=config, use_db=False)

        assert engine.config.dry_run is True
        assert engine._use_db is False

    def test_execution_config_defaults(self):
        """测试执行配置默认值。"""
        config = ExecutionConfig()

        assert config.order_type.value == "LMT"  # 限价单更安全
        assert config.time_in_force.value == "DAY"
        assert config.max_slippage_pct == 2.0
        assert config.retry_attempts == 3
        assert config.retry_delay_seconds == 5.0

    def test_calculate_shares(self):
        """测试股数计算。"""
        config = ExecutionConfig(dry_run=True)
        engine = AutoInvestEngine(config=config, use_db=False)

        # 测试正常计算
        shares = engine._calculate_shares(1000.0, 50.0)
        assert shares == 20

        # 测试向下取整
        shares = engine._calculate_shares(1000.0, 33.33)
        assert shares == 30

        # 测试零价格
        shares = engine._calculate_shares(1000.0, 0.0)
        assert shares == 0

    def test_execution_history(self):
        """测试执行历史追踪。"""
        config = ExecutionConfig(dry_run=True)
        engine = AutoInvestEngine(config=config, use_db=False)

        # 添加模拟结果
        from libs.rebalancer.auto_invest_engine import ExecutionResult

        result = ExecutionResult(success=True, filled_shares=10, filled_price=50.0)
        engine._execution_history.append(result)

        history = engine.get_execution_history()
        assert len(history) == 1

        engine.clear_history()
        assert len(engine.get_execution_history()) == 0


class TestRebalanceEngine:
    """调仓引擎测试。"""

    def test_engine_initialization(self):
        """测试引擎初始化。"""
        config = RebalanceConfig(dry_run=True)
        engine = RebalanceEngine(config=config, use_db=False)

        assert engine.config.dry_run is True
        assert engine.config.rebalance_threshold == 0.05  # 0~1 体系

    def test_calculate_target_weights(self):
        """测试目标权重计算。"""
        config = RebalanceConfig(dry_run=True)
        engine = RebalanceEngine(config=config, use_db=False)

        # 模拟持仓（使用完整的 PositionSnapshot）
        from libs.schemas.broker import PositionSnapshot

        portfolio = [
            PositionSnapshot(
                pos_id=uuid4(),
                account_id="test-account",
                ts=datetime.now(timezone.utc),
                symbol="AAPL",
                quantity=100,
                market_value=15000.0,
                asset_class="equity",
            ),
            PositionSnapshot(
                pos_id=uuid4(),
                account_id="test-account",
                ts=datetime.now(timezone.utc),
                symbol="GOOGL",
                quantity=50,
                market_value=7500.0,
                asset_class="equity",
            ),
        ]
        nav = 100000.0

        # 目标权重
        target_weights = {
            "AAPL": 20.0,
            "GOOGL": 10.0,
            "MSFT": 15.0,  # 新标的
        }

        targets = engine.calculate_target_weights(portfolio, nav, target_weights)

        assert len(targets) == 3
        aapl_target = next(t for t in targets if t.symbol == "AAPL")
        assert aapl_target.current_pct == 15.0
        assert aapl_target.target_pct == 20.0
        assert aapl_target.deviation == 5.0

    def test_generate_rebalance_trades_with_threshold(self):
        """测试调仓交易生成（带阈值过滤）。"""
        config = RebalanceConfig(dry_run=True, rebalance_threshold=0.05)  # 5% 阈值
        engine = RebalanceEngine(config=config, use_db=False)

        from libs.rebalancer.rebalance_engine import TargetWeight

        # 创建目标权重（使用 0~1 体系）
        targets = [
            TargetWeight(
                symbol="AAPL",
                target_pct=0.20,  # 0~1 体系
                current_pct=0.10,
                deviation=0.10,  # 10% 超过 5% 阈值
                target_value=20000.0,
                current_value=10000.0,
                trade_value=10000.0,
                trade_shares=100,
            ),
            TargetWeight(
                symbol="GOOGL",
                target_pct=0.10,
                current_pct=0.08,
                deviation=0.02,  # 2% 低于 5% 阈值，应被过滤
                target_value=10000.0,
                current_value=8000.0,
                trade_value=2000.0,
                trade_shares=20,
            ),
        ]

        trades = engine.generate_rebalance_trades(targets, nav=100000.0)

        # 只有 AAPL 应该被包含（偏差超过阈值）
        assert len(trades) == 1
        assert trades[0].symbol == "AAPL"

    def test_rebalance_plan_creation(self):
        """测试调仓计划创建。"""
        config = RebalanceConfig(dry_run=True)
        engine = RebalanceEngine(config=config, use_db=False)

        from libs.schemas.broker import PositionSnapshot

        portfolio = [
            PositionSnapshot(
                pos_id=uuid4(),
                account_id="test-account",
                ts=datetime.now(timezone.utc),
                symbol="AAPL",
                quantity=100,
                market_value=15000.0,
                asset_class="equity",
            ),
        ]
        nav = 100000.0
        target_weights = {"AAPL": 20.0}

        plan = engine.create_rebalance_plan(
            account_id="test-account",
            portfolio=portfolio,
            nav=nav,
            target_weights=target_weights,
            frequency=RebalanceFrequency.WEEKLY,
        )

        assert plan.account_id == "test-account"
        assert plan.frequency == RebalanceFrequency.WEEKLY
        assert plan.status.value == "pending"
        assert len(plan.targets) > 0


class TestTCAAnalyzer:
    """TCA 分析器测试。"""

    def test_analyzer_initialization(self):
        """测试分析器初始化。"""
        analyzer = TCAAnalyzer(use_db=False)
        assert analyzer._use_db is False

    def test_calculate_slippage_buy(self):
        """测试买入滑点计算。"""
        analyzer = TCAAnalyzer(use_db=False)

        # 买入：实际成交价高于订单价为负滑点
        result = analyzer.calculate_slippage(
            order_price=100.0,
            fill_price=101.0,
            quantity=100,
            side="buy",
        )

        assert result["slippage_bps"] == 100.0  # 1% = 100bps (positive cost)
        assert result["slippage_usd"] == 100.0
        assert result["slippage_pct"] == 1.0

    def test_calculate_slippage_sell(self):
        """测试卖出滑点计算。"""
        analyzer = TCAAnalyzer(use_db=False)

        # 卖出：实际成交价低于订单价为负滑点
        result = analyzer.calculate_slippage(
            order_price=100.0,
            fill_price=99.0,
            quantity=100,
            side="sell",
        )

        assert result["slippage_bps"] == 100.0  # 卖出滑点也是正数（成本）
        assert result["slippage_usd"] == 100.0
        assert result["slippage_pct"] == 1.0

    def test_execution_score_calculation(self):
        """测试执行质量评分计算。"""
        analyzer = TCAAnalyzer(use_db=False)

        # 优秀执行（总成本 < 25bps）
        score, rating = analyzer.calculate_execution_score(
            slippage_bps=10.0,
            market_impact_bps=5.0,
            timing_cost_bps=5.0,
            benchmark_bps=50.0,
        )
        assert score >= 90.0
        assert rating == "Excellent"

        # 良好执行（总成本 < 50bps）
        score, rating = analyzer.calculate_execution_score(
            slippage_bps=20.0,
            market_impact_bps=10.0,
            timing_cost_bps=10.0,
            benchmark_bps=50.0,
        )
        assert 75.0 <= score < 90.0
        assert rating == "Good"

        # 差执行（总成本 > 100bps）
        score, rating = analyzer.calculate_execution_score(
            slippage_bps=50.0,
            market_impact_bps=30.0,
            timing_cost_bps=30.0,
            benchmark_bps=50.0,
        )
        assert score < 50.0
        assert rating == "Poor"

    def test_analyze_trade(self):
        """测试完整交易分析。"""
        analyzer = TCAAnalyzer(use_db=False)

        tca = analyzer.analyze_trade(
            order_id="test-order-1",
            symbol="AAPL",
            side="buy",
            quantity=100,
            order_price=100.0,
            fill_price=100.5,
            arrival_price=100.0,
        )

        assert tca.order_id == "test-order-1"
        assert tca.symbol == "AAPL"
        assert tca.side == "buy"
        assert tca.quantity == 100
        assert tca.fill_price == 100.5
        assert tca.slippage_bps == 50.0  # 0.5% = 50bps (positive cost)
        assert tca.execution_score >= 0.0
        assert tca.execution_score <= 100.0

    def test_tca_report_generation(self):
        """测试 TCA 报告生成。"""
        analyzer = TCAAnalyzer(use_db=False)

        # 先进行分析
        analyzer.analyze_trade(
            order_id="test-order-2",
            symbol="GOOGL",
            side="sell",
            quantity=50,
            order_price=150.0,
            fill_price=149.5,
        )

        # 生成报告
        report = analyzer.generate_tca_report("test-order-2", include_breakdown=True)

        assert "order_id" in report
        assert report["order_id"] == "test-order-2"
        assert "symbol" in report
        assert report["symbol"] == "GOOGL"
        assert "cost_breakdown" in report


class TestDisciplineScorer:
    """纪律评分器测试。"""

    def test_scorer_initialization(self):
        """测试评分器初始化。"""
        scorer = DisciplineScorer(use_db=False)
        assert scorer._use_db is False

    def test_plan_adherence_score_perfect(self):
        """测试完美计划依从性评分。"""
        scorer = DisciplineScorer(use_db=False)

        trade = {
            "side": "buy",
            "quantity": 100,
            "fill_price": 100.0,
            "execution_time": "10:00",
        }
        plan = {
            "side": "buy",
            "quantity": 100,
            "limit_price": 100.0,
            "execution_window": ["09:30", "10:30"],
        }

        score = scorer.calculate_plan_adherence_score(trade, plan)
        assert score == 100.0

    def test_plan_adherence_score_violations(self):
        """测试计划依从性违规评分。"""
        scorer = DisciplineScorer(use_db=False)

        trade = {
            "side": "sell",  # 方向错误
            "quantity": 150,  # 数量偏差 50%
            "fill_price": 110.0,  # 价格偏差 10%
        }
        plan = {
            "side": "buy",
            "quantity": 100,
            "limit_price": 100.0,
        }

        score = scorer.calculate_plan_adherence_score(trade, plan)
        assert score <= 70.0  # 高滑点执行质量 ≤70  # 多项违规，分数应较低

    def test_execution_quality_score(self):
        """测试执行质量评分。"""
        scorer = DisciplineScorer(use_db=False)

        # 优秀执行（低滑点）
        trade = {
            "side": "buy",
            "fill_price": 100.0,
            "slippage_bps": 5.0,
            "execution_time_ms": 100,
        }

        score = scorer.calculate_execution_quality_score(trade, benchmark_vwap=100.0)
        assert score >= 90.0

        # 差执行（高滑点）
        trade["slippage_bps"] = 60.0
        score = scorer.calculate_execution_quality_score(trade, benchmark_vwap=100.0)
        assert score <= 70.0  # 高滑点执行质量 ≤70

    def test_risk_respect_score_violations(self):
        """测试风险尊重评分（违规场景）。"""
        scorer = DisciplineScorer(use_db=False)

        trade = {
            "trade_value": 100000.0,  # 超限
            "position_pct": 50.0,  # 超限
            "trade_time": "20:00",  # 非交易时间
            "emotion_tag": "revenge_trading",  # 情绪化交易
        }
        policy = {
            "max_single_trade_usd": 50000.0,
            "max_position_pct": 25.0,
            "rth_start": "09:30",
            "rth_end": "16:00",
            "allow_outside_rth": False,
        }

        score = scorer.calculate_risk_respect_score(trade, policy)
        assert score < 50.0  # 多项违规，分数应很低
        assert len(trade.get("rule_violations", [])) > 0

    def test_overall_score_calculation(self):
        """测试综合评分计算。"""
        scorer = DisciplineScorer(use_db=False)

        # 加权平均
        overall_score, rating = scorer.calculate_overall_score(
            plan_adherence_score=90.0,
            execution_quality_score=80.0,
            risk_respect_score=70.0,
            plan_adherence_weight=0.4,
            execution_quality_weight=0.3,
            risk_respect_weight=0.3,
        )

        expected = 90.0 * 0.4 + 80.0 * 0.3 + 70.0 * 0.3
        assert abs(overall_score - expected) < 0.1
        assert rating == "Good"

    def test_score_trade_complete(self):
        """测试完整交易评分。"""
        scorer = DisciplineScorer(use_db=False)

        trade = {
            "side": "buy",
            "quantity": 100,
            "fill_price": 100.0,
            "slippage_bps": 10.0,
            "trade_value": 10000.0,
            "position_pct": 10.0,
            "trade_time": "10:00",
            "trade_date": datetime.now(timezone.utc),
        }
        plan = {
            "side": "buy",
            "quantity": 100,
            "limit_price": 100.0,
        }
        policy = {
            "max_single_trade_usd": 50000.0,
            "max_position_pct": 25.0,
            "rth_start": "09:30",
            "rth_end": "16:00",
        }

        score = scorer.score_trade(
            order_id="test-order-3",
            symbol="MSFT",
            trade=trade,
            plan=plan,
            policy=policy,
            benchmark_vwap=100.0,
        )

        assert score.order_id == "test-order-3"
        assert score.symbol == "MSFT"
        assert score.overall_score >= 0.0
        assert score.overall_score <= 100.0
        assert score.overall_rating in ["Excellent", "Good", "Fair", "Poor"]

    def test_discipline_report_generation(self):
        """测试纪律评分报告生成。"""
        scorer = DisciplineScorer(use_db=False)

        # 先进行评分
        scorer.score_trade(
            order_id="test-order-4",
            symbol="AAPL",
            trade={
                "side": "buy",
                "quantity": 100,
                "fill_price": 100.0,
                "slippage_bps": 10.0,
                "trade_value": 10000.0,
                "position_pct": 10.0,
                "trade_time": "10:00",
                "trade_date": datetime.now(timezone.utc),
            },
            plan={
                "side": "buy",
                "quantity": 100,
                "limit_price": 100.0,
            },
            policy={
                "max_single_trade_usd": 50000.0,
                "max_position_pct": 25.0,
                "rth_start": "09:30",
                "rth_end": "16:00",
            },
        )

        # 生成报告
        report = scorer.generate_discipline_report(
            "test-order-4", include_breakdown=True
        )

        assert "order_id" in report
        assert report["order_id"] == "test-order-4"
        assert "overall_assessment" in report
        assert "score_breakdown" in report


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
