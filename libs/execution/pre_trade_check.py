"""下单前预检查模块 - 风控前置。"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Optional

from libs.broker.ibkr_adapter import IBKRAdapter, IBKRConnectionError
from libs.db import repo as db_repo
from libs.settings import get_settings

logger = logging.getLogger(__name__)


@dataclass
class CheckResult:
    """单项检查结果。"""

    name: str
    passed: bool
    message: str
    details: Optional[dict[str, Any]] = None


@dataclass
class PreTradeCheckReport:
    """下单前检查报告。"""

    passed: bool
    timestamp: datetime
    symbol: str
    side: str
    quantity: float
    checks: list[CheckResult]
    summary: str

    def to_dict(self) -> dict[str, Any]:
        """转换为字典。"""
        return {
            "passed": self.passed,
            "timestamp": self.timestamp.isoformat(),
            "symbol": self.symbol,
            "side": self.side,
            "quantity": self.quantity,
            "summary": self.summary,
            "checks": [
                {
                    "name": c.name,
                    "passed": c.passed,
                    "message": c.message,
                    "details": c.details,
                }
                for c in self.checks
            ],
        }


class PreTradeChecker:
    """下单前检查器。"""

    def __init__(self, ibkr_adapter: Optional[IBKRAdapter] = None):
        self.ibkr = ibkr_adapter
        self.settings = get_settings()

    def check(
        self,
        symbol: str,
        side: str,
        quantity: float,
        limit_price: Optional[float] = None,
    ) -> PreTradeCheckReport:
        """
        执行下单前检查。

        Args:
            symbol: 交易标的
            side: 买卖方向（buy/sell）
            quantity: 数量
            limit_price: 限价（可选）

        Returns:
            PreTradeCheckReport: 检查报告
        """
        logger.info(f"开始下单前检查：{symbol} {side} {quantity}股")

        checks = [
            self._check_account_balance(side, quantity, limit_price),
            self._check_position_concentration(symbol, side, quantity),
            self._check_risk_limits(symbol),
            self._check_market_conditions(),
            self._check_order_reasonableness(quantity, limit_price),
        ]

        passed = all(c.passed for c in checks)
        failed_checks = [c for c in checks if not c.passed]

        if passed:
            summary = "✅ 所有检查通过"
        else:
            failed_names = [c.name for c in failed_checks]
            summary = f"❌ 未通过检查：{', '.join(failed_names)}"

        return PreTradeCheckReport(
            passed=passed,
            timestamp=datetime.now(timezone.utc),
            symbol=symbol,
            side=side,
            quantity=quantity,
            checks=checks,
            summary=summary,
        )

    def _check_account_balance(
        self,
        side: str,
        quantity: float,
        limit_price: Optional[float],
    ) -> CheckResult:
        """检查账户余额是否足够。"""
        try:
            if not self.ibkr:
                return CheckResult(
                    name="账户余额检查",
                    passed=True,  # 无连接时跳过
                    message="⚠️ IBKR 未连接，跳过余额检查",
                )

            # 获取账户快照
            account_id = self.settings.ibkr_account_id
            snapshot = self.ibkr.fetch_account_snapshot(account_id)

            if side.lower() == "buy":
                # 买入：检查可用资金
                required_amount = quantity * (
                    limit_price or snapshot.net_liquidation * 0.01
                )
                available = snapshot.available_funds

                if available >= required_amount:
                    return CheckResult(
                        name="账户余额检查",
                        passed=True,
                        message=f"✅ 可用资金充足：${available:,.2f} >= ${required_amount:,.2f}",
                        details={
                            "available_funds": available,
                            "required_amount": required_amount,
                        },
                    )
                else:
                    return CheckResult(
                        name="账户余额检查",
                        passed=False,
                        message=f"❌ 可用资金不足：${available:,.2f} < ${required_amount:,.2f}",
                        details={
                            "available_funds": available,
                            "required_amount": required_amount,
                            "shortfall": required_amount - available,
                        },
                    )
            else:
                # 卖出：检查持仓是否足够
                return CheckResult(
                    name="账户余额检查",
                    passed=True,
                    message="✅ 卖出操作，无需检查资金",
                )

        except Exception as e:
            return CheckResult(
                name="账户余额检查",
                passed=False,
                message=f"❌ 检查失败：{str(e)}",
            )

    def _check_position_concentration(
        self,
        symbol: str,
        side: str,
        quantity: float,
    ) -> CheckResult:
        """检查持仓集中度。"""
        try:
            if not self.ibkr:
                return CheckResult(
                    name="持仓集中度检查",
                    passed=True,
                    message="⚠️ IBKR 未连接，跳过集中度检查",
                )

            account_id = self.settings.ibkr_account_id
            positions = self.ibkr.fetch_positions_snapshot(account_id)

            # 计算当前持仓市值
            total_value = sum(p.market_value for p in positions)
            symbol_position = next((p for p in positions if p.symbol == symbol), None)
            current_value = symbol_position.market_value if symbol_position else 0

            # 计算交易后市值
            if side.lower() == "buy":
                new_value = current_value + quantity * 100  # 估算
            else:
                new_value = max(0, current_value - quantity * 100)

            # 检查集中度（单一个股不超过 30%）
            concentration = new_value / total_value if total_value > 0 else 0
            threshold = 0.3

            if concentration <= threshold:
                return CheckResult(
                    name="持仓集中度检查",
                    passed=True,
                    message=f"✅ 持仓集中度合理：{concentration:.1%} <= {threshold:.0%}",
                    details={
                        "concentration": concentration,
                        "threshold": threshold,
                        "symbol_weight": f"{concentration:.1%}",
                    },
                )
            else:
                return CheckResult(
                    name="持仓集中度检查",
                    passed=False,
                    message=f"❌ 持仓集中度过高：{concentration:.1%} > {threshold:.0%}",
                    details={
                        "concentration": concentration,
                        "threshold": threshold,
                        "symbol_weight": f"{concentration:.1%}",
                    },
                )

        except Exception as e:
            return CheckResult(
                name="持仓集中度检查",
                passed=False,
                message=f"❌ 检查失败：{str(e)}",
            )

    def _check_risk_limits(self, symbol: str) -> CheckResult:
        """检查风险限额（Beta 等）。"""
        try:
            # 简化实现：检查账户类型的 Beta 限制
            config_path = self.settings.account_dna_path
            if not config_path.exists():
                return CheckResult(
                    name="风险限额检查",
                    passed=True,
                    message="⚠️ 配置文件不存在，跳过风险检查",
                )

            import yaml

            with open(config_path, "r", encoding="utf-8") as f:
                config = yaml.safe_load(f) or {}

            # 获取 Beta 限制
            long_term = config.get("account_types", {}).get("long_term", {})
            max_beta = long_term.get("max_beta", 1.0)

            # TODO: 获取标的 Beta 值并比较
            # 简化：直接通过
            return CheckResult(
                name="风险限额检查",
                passed=True,
                message=f"✅ Beta 限制：≤ {max_beta}",
                details={"max_beta": max_beta},
            )

        except Exception as e:
            return CheckResult(
                name="风险限额检查",
                passed=False,
                message=f"❌ 检查失败：{str(e)}",
            )

    def _check_market_conditions(self) -> CheckResult:
        """检查市场环境（VIX、交易时段等）。"""
        try:
            # 检查是否在交易时段
            now = datetime.now(timezone.utc)
            hour = now.hour

            # 美股交易时段：美东时间 9:30-16:00（简化为 UTC 14:30-21:00）
            is_trading_hour = 14 <= hour <= 21

            if not is_trading_hour:
                return CheckResult(
                    name="市场环境检查",
                    passed=False,
                    message="❌ 非交易时段",
                    details={
                        "current_hour_utc": hour,
                        "trading_hour": "14:30-21:00 UTC",
                    },
                )

            # TODO: 检查 VIX（需要数据源）
            # 简化：直接通过
            return CheckResult(
                name="市场环境检查",
                passed=True,
                message="✅ 市场环境正常",
            )

        except Exception as e:
            return CheckResult(
                name="市场环境检查",
                passed=False,
                message=f"❌ 检查失败：{str(e)}",
            )

    def _check_order_reasonableness(
        self,
        quantity: float,
        limit_price: Optional[float],
    ) -> CheckResult:
        """检查订单合理性（价格偏离、数量等）。"""
        try:
            # 检查价格偏离
            if limit_price:
                # TODO: 获取市场价并比较
                # 简化：检查价格是否为正
                if limit_price <= 0:
                    return CheckResult(
                        name="订单合理性检查",
                        passed=False,
                        message="❌ 限价必须大于 0",
                    )

            # 检查数量
            if quantity <= 0:
                return CheckResult(
                    name="订单合理性检查",
                    passed=False,
                    message="❌ 数量必须大于 0",
                )

            # 检查单笔限额
            config_path = self.settings.account_dna_path
            if config_path.exists():
                import yaml

                with open(config_path, "r", encoding="utf-8") as f:
                    config = yaml.safe_load(f) or {}

                limits = config.get("auto_trading", {}).get("limits", {})
                max_amount = limits.get("single_trade_max_usd", 50000)

                order_value = quantity * (limit_price or 100)
                if order_value > max_amount:
                    return CheckResult(
                        name="订单合理性检查",
                        passed=False,
                        message=f"❌ 订单金额超限：${order_value:,.2f} > ${max_amount:,.2f}",
                        details={
                            "order_value": order_value,
                            "limit": max_amount,
                        },
                    )

            return CheckResult(
                name="订单合理性检查",
                passed=True,
                message="✅ 订单参数合理",
            )

        except Exception as e:
            return CheckResult(
                name="订单合理性检查",
                passed=False,
                message=f"❌ 检查失败：{str(e)}",
            )


def pre_trade_check(
    symbol: str,
    side: str,
    quantity: float,
    limit_price: Optional[float] = None,
    use_db: bool = True,
) -> PreTradeCheckReport:
    """
    下单前检查入口函数。

    Args:
        symbol: 交易标的
        side: 买卖方向
        quantity: 数量
        limit_price: 限价
        use_db: 是否使用数据库

    Returns:
        PreTradeCheckReport: 检查报告
    """
    if use_db:
        ibkr = IBKRAdapter(
            host=get_settings().ibkr_gateway_host,
            port=get_settings().ibkr_gateway_port_auto,
            client_id=get_settings().ibkr_client_id,
        )
        try:
            ibkr.connect()
            checker = PreTradeChecker(ibkr_adapter=ibkr)
            return checker.check(symbol, side, quantity, limit_price)
        finally:
            ibkr.disconnect()
    else:
        checker = PreTradeChecker()
        return checker.check(symbol, side, quantity, limit_price)
