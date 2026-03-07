"""下单前预检查模块测试。"""

import pytest
from datetime import datetime, timezone
from libs.execution.pre_trade_check import (
    PreTradeChecker,
    CheckResult,
    PreTradeCheckReport,
    pre_trade_check,
)


class TestCheckResult:
    """CheckResult 测试。"""

    def test_passed_check(self):
        """测试通过检查。"""
        result = CheckResult(
            name="测试检查", passed=True, message="✅ 通过", details={"key": "value"}
        )
        assert result.passed is True
        assert result.name == "测试检查"
        assert result.message == "✅ 通过"
        assert result.details == {"key": "value"}

    def test_failed_check(self):
        """测试失败检查。"""
        result = CheckResult(
            name="测试检查",
            passed=False,
            message="❌ 失败",
        )
        assert result.passed is False
        assert result.details is None


class TestPreTradeCheckReport:
    """PreTradeCheckReport 测试。"""

    def test_report_to_dict(self):
        """测试报告转字典。"""
        report = PreTradeCheckReport(
            passed=True,
            timestamp=datetime.now(timezone.utc),
            symbol="AAPL",
            side="buy",
            quantity=100,
            checks=[
                CheckResult(name="检查 1", passed=True, message="通过"),
                CheckResult(name="检查 2", passed=False, message="失败"),
            ],
            summary="测试总结",
        )

        data = report.to_dict()
        assert data["passed"] is True
        assert data["symbol"] == "AAPL"
        assert data["side"] == "buy"
        assert data["quantity"] == 100
        assert len(data["checks"]) == 2
        assert data["summary"] == "测试总结"


class TestPreTradeChecker:
    """PreTradeChecker 测试。"""

    def test_check_without_ibkr(self):
        """测试无 IBKR 连接时的检查。"""
        checker = PreTradeChecker(ibkr_adapter=None)
        report = checker.check("AAPL", "buy", 100, limit_price=150.0)

        assert isinstance(report, PreTradeCheckReport)
        # 无连接时大部分检查会跳过或失败
        assert report.symbol == "AAPL"
        assert report.side == "buy"
        assert report.quantity == 100

    def test_check_with_invalid_quantity(self):
        """测试无效数量。"""
        checker = PreTradeChecker()
        report = checker.check("AAPL", "buy", -100, limit_price=150.0)

        assert report.passed is False
        assert "数量必须大于 0" in report.summary or "订单合理性" in report.summary

    def test_check_with_invalid_price(self):
        """测试无效价格。"""
        checker = PreTradeChecker()
        report = checker.check("AAPL", "buy", 100, limit_price=-50.0)

        assert report.passed is False
        assert "限价必须大于 0" in report.summary or "订单合理性" in report.summary

    def test_pre_trade_check_function(self):
        """测试入口函数。"""
        report = pre_trade_check(
            symbol="AAPL",
            side="buy",
            quantity=100,
            limit_price=150.0,
            use_db=False,  # 不使用数据库
        )

        assert isinstance(report, PreTradeCheckReport)
        assert report.symbol == "AAPL"


class TestMarketConditionsCheck:
    """市场环境检查测试。"""

    def test_trading_hours(self):
        """测试交易时段检查逻辑。"""
        checker = PreTradeChecker()

        # 检查方法存在
        assert hasattr(checker, "_check_market_conditions")

        result = checker._check_market_conditions()
        assert isinstance(result, CheckResult)
        assert result.name == "市场环境检查"


class TestOrderReasonablenessCheck:
    """订单合理性检查测试。"""

    def test_valid_order(self):
        """测试有效订单。"""
        checker = PreTradeChecker()
        result = checker._check_order_reasonableness(quantity=100, limit_price=150.0)

        assert isinstance(result, CheckResult)
        assert result.name == "订单合理性检查"

    def test_invalid_quantity(self):
        """测试无效数量。"""
        checker = PreTradeChecker()
        result = checker._check_order_reasonableness(quantity=-100, limit_price=150.0)

        assert result.passed is False
        assert "数量必须大于 0" in result.message

    def test_invalid_price(self):
        """测试无效价格。"""
        checker = PreTradeChecker()
        result = checker._check_order_reasonableness(quantity=100, limit_price=-50.0)

        assert result.passed is False
        assert "限价必须大于 0" in result.message
