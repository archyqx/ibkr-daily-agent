"""交易后审计模块测试。"""

import pytest
from datetime import datetime, timezone
from libs.execution.post_trade_audit import (
    PostTradeAuditor,
    SlippageAnalysis,
    ComplianceCheck,
    PostTradeAuditReport,
    post_trade_audit,
)


class TestSlippageAnalysis:
    """滑点分析测试。"""

    def test_slippage_to_dict(self):
        """测试滑点分析转字典。"""
        slippage = SlippageAnalysis(
            expected_price=150.00,
            actual_price=149.50,
            slippage_amount=0.50,
            slippage_pct=0.0033,
            quality="excellent",
        )

        data = slippage.to_dict()
        assert data["expected_price"] == 150.00
        assert data["actual_price"] == 149.50
        assert data["quality"] == "excellent"
        assert "slippage_pct" in data


class TestComplianceCheck:
    """合规检查测试。"""

    def test_passed_check(self):
        """测试通过的检查。"""
        check = ComplianceCheck(
            rule="价格限制检查",
            passed=True,
            message="✅ 成交价优于限价",
            details={"saved": 50.0},
        )
        assert check.passed is True
        assert check.details is not None

    def test_failed_check(self):
        """测试失败的计算。"""
        check = ComplianceCheck(
            rule="账户 DNA 检查",
            passed=False,
            message="❌ 单笔金额超限",
        )
        assert check.passed is False
        assert check.details is None


class TestPostTradeAuditReport:
    """审计报告测试。"""

    def test_report_to_dict(self):
        """测试报告转字典。"""
        report = PostTradeAuditReport(
            audit_id="test-uuid",
            timestamp=datetime.now(timezone.utc),
            symbol="AAPL",
            side="buy",
            quantity=100,
            limit_price=150.00,
            filled_price=149.50,
            filled_amount=14950.00,
            slippage=SlippageAnalysis(
                expected_price=150.00,
                actual_price=149.50,
                slippage_amount=0.50,
                slippage_pct=0.0033,
                quality="excellent",
            ),
            compliance_checks=[
                ComplianceCheck(rule="检查 1", passed=True, message="通过"),
                ComplianceCheck(rule="检查 2", passed=False, message="失败"),
            ],
            overall_score=95.0,
            summary="测试总结",
        )

        data = report.to_dict()
        assert data["symbol"] == "AAPL"
        assert data["overall_score"] == 95.0
        assert data["slippage"] is not None
        assert len(data["compliance_checks"]) == 2


class TestPostTradeAuditor:
    """审计器测试。"""

    def test_audit_buy_order_excellent_execution(self):
        """测试买入订单优秀执行。"""
        auditor = PostTradeAuditor()
        report = auditor.audit(
            symbol="AAPL",
            side="buy",
            quantity=100,
            limit_price=150.00,
            filled_price=148.00,  # 成交价远低于限价，优秀（>1%）
        )
        
        assert report.overall_score >= 90
        assert report.slippage is not None
        assert report.slippage.quality in ["excellent", "good"]

    def test_audit_buy_order_poor_execution(self):
        """测试买入订单差执行。"""
        auditor = PostTradeAuditor()
        report = auditor.audit(
            symbol="AAPL",
            side="buy",
            quantity=100,
            limit_price=150.00,
            filled_price=152.00,  # 成交价高于限价，差
        )

        assert report.overall_score < 75
        assert report.slippage is not None
        assert report.slippage.quality == "poor"

    def test_audit_sell_order_good_execution(self):
        """测试卖出订单良好执行。"""
        auditor = PostTradeAuditor()
        report = auditor.audit(
            symbol="AAPL",
            side="sell",
            quantity=100,
            limit_price=150.00,
            filled_price=151.00,  # 成交价高于限价，好
        )

        assert report.overall_score >= 75
        assert report.slippage is not None
        assert report.slippage.quality in ["excellent", "good"]

    def test_audit_market_order(self):
        """测试市价单（无限价）。"""
        auditor = PostTradeAuditor()
        report = auditor.audit(
            symbol="AAPL",
            side="buy",
            quantity=100,
            limit_price=None,  # 市价单
            filled_price=150.00,
        )

        assert report.slippage is None  # 市价单无滑点分析
        assert report.symbol == "AAPL"

    def test_audit_compliance_check(self):
        """测试合规检查。"""
        auditor = PostTradeAuditor()
        report = auditor.audit(
            symbol="AAPL",
            side="buy",
            quantity=100,
            limit_price=150.00,
            filled_price=149.50,
        )

        # 检查合规检查项存在
        assert len(report.compliance_checks) >= 1

        # 至少应该有价格限制检查
        rules = [c.rule for c in report.compliance_checks]
        assert "价格限制检查" in rules

    def test_overall_score_calculation(self):
        """测试总体评分计算。"""
        auditor = PostTradeAuditor()

        # 优秀执行应该高分
        report_excellent = auditor.audit(
            symbol="AAPL",
            side="buy",
            quantity=100,
            limit_price=150.00,
            filled_price=148.00,  # 大幅优于限价
        )

        # 差执行应该低分
        report_poor = auditor.audit(
            symbol="AAPL",
            side="buy",
            quantity=100,
            limit_price=150.00,
            filled_price=153.00,  # 大幅劣于限价
        )

        assert report_excellent.overall_score > report_poor.overall_score


class TestPostTradeAuditFunction:
    """入口函数测试。"""

    def test_post_trade_audit_function(self):
        """测试审计入口函数。"""
        report = post_trade_audit(
            symbol="AAPL",
            side="buy",
            quantity=100,
            limit_price=150.00,
            filled_price=149.50,
        )

        assert isinstance(report, PostTradeAuditReport)
        assert report.symbol == "AAPL"
        assert report.side == "buy"
        assert report.quantity == 100

    def test_audit_with_timestamp(self):
        """测试带时间戳的审计。"""
        filled_at = datetime(2026, 3, 6, 10, 30, 0, tzinfo=timezone.utc)
        report = post_trade_audit(
            symbol="AAPL",
            side="buy",
            quantity=100,
            limit_price=150.00,
            filled_price=149.50,
            filled_at=filled_at,
        )

        assert report.timestamp == filled_at


class TestSlippageQuality:
    """滑点质量判定测试。"""

    def test_buy_excellent_threshold(self):
        """测试买入优秀滑点阈值。"""
        auditor = PostTradeAuditor()
        report = auditor.audit(
            symbol="AAPL",
            side="buy",
            quantity=100,
            limit_price=100.00,
            filled_price=99.00,  # 1% 优于限价
        )

        assert report.slippage.quality == "excellent"

    def test_buy_good_threshold(self):
        """测试买入良好滑点阈值。"""
        auditor = PostTradeAuditor()
        report = auditor.audit(
            symbol="AAPL",
            side="buy",
            quantity=100,
            limit_price=100.00,
            filled_price=99.90,  # 0.1% 优于限价
        )

        assert report.slippage.quality == "good"

    def test_sell_excellent_threshold(self):
        """测试卖出优秀滑点阈值。"""
        auditor = PostTradeAuditor()
        report = auditor.audit(
            symbol="AAPL",
            side="sell",
            quantity=100,
            limit_price=100.00,
            filled_price=101.00,  # 1% 优于限价
        )

        assert report.slippage.quality == "excellent"
