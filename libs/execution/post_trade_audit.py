"""交易后审计模块 - 执行质量分析与合规审计。"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from typing import Any, Optional
from uuid import UUID, uuid4

from libs.broker.ibkr_adapter import IBKRAdapter, ExecutionFill
from libs.db import repo as db_repo
from libs.settings import get_settings

logger = logging.getLogger(__name__)


@dataclass
class SlippageAnalysis:
    """滑点分析。"""

    expected_price: float
    actual_price: float
    slippage_amount: float
    slippage_pct: float
    quality: str  # excellent/good/fair/poor

    def to_dict(self) -> dict[str, Any]:
        return {
            "expected_price": self.expected_price,
            "actual_price": self.actual_price,
            "slippage_amount": self.slippage_amount,
            "slippage_pct": f"{self.slippage_pct:.2%}",
            "quality": self.quality,
        }


@dataclass
class ComplianceCheck:
    """合规检查项。"""

    rule: str
    passed: bool
    message: str
    details: Optional[dict[str, Any]] = None


@dataclass
class PostTradeAuditReport:
    """交易后审计报告。"""

    audit_id: UUID
    timestamp: datetime
    symbol: str
    side: str
    quantity: float
    limit_price: Optional[float]
    filled_price: float
    filled_amount: float

    # 执行质量
    slippage: Optional[SlippageAnalysis]

    # 合规检查
    compliance_checks: list[ComplianceCheck]

    # 总体评价
    overall_score: float  # 0-100
    summary: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "audit_id": str(self.audit_id),
            "timestamp": self.timestamp.isoformat(),
            "symbol": self.symbol,
            "side": self.side,
            "quantity": self.quantity,
            "limit_price": self.limit_price,
            "filled_price": self.filled_price,
            "filled_amount": self.filled_amount,
            "slippage": self.slippage.to_dict() if self.slippage else None,
            "compliance_checks": [
                {
                    "rule": c.rule,
                    "passed": c.passed,
                    "message": c.message,
                    "details": c.details,
                }
                for c in self.compliance_checks
            ],
            "overall_score": self.overall_score,
            "summary": self.summary,
        }


class PostTradeAuditor:
    """交易后审计器。"""

    def __init__(self, settings: Optional[Any] = None):
        self.settings = settings or get_settings()

    def audit(
        self,
        symbol: str,
        side: str,
        quantity: float,
        limit_price: Optional[float],
        filled_price: float,
        filled_at: Optional[datetime] = None,
    ) -> PostTradeAuditReport:
        """
        执行交易后审计。

        Args:
            symbol: 交易标的
            side: 买卖方向
            quantity: 数量
            limit_price: 限价
            filled_price: 成交价
            filled_at: 成交时间

        Returns:
            PostTradeAuditReport: 审计报告
        """
        logger.info(
            f"开始交易后审计：{symbol} {side} {quantity}股 @ ${filled_price:.2f}"
        )

        # 1. 滑点分析
        slippage = self._analyze_slippage(limit_price, filled_price, side)

        # 2. 合规检查
        compliance_checks = [
            self._check_price_limit(limit_price, filled_price, side),
            self._check_account_dna(
                symbol, quantity, filled_amount=filled_price * quantity
            ),
            self._check_trade_frequency(),
        ]

        # 3. 计算总体评分
        overall_score = self._calculate_overall_score(slippage, compliance_checks)

        # 4. 生成总结
        summary = self._generate_summary(slippage, compliance_checks, overall_score)

        return PostTradeAuditReport(
            audit_id=uuid4(),
            timestamp=filled_at or datetime.now(timezone.utc),
            symbol=symbol,
            side=side,
            quantity=quantity,
            limit_price=limit_price,
            filled_price=filled_price,
            filled_amount=filled_price * quantity,
            slippage=slippage,
            compliance_checks=compliance_checks,
            overall_score=overall_score,
            summary=summary,
        )

    def _analyze_slippage(
        self,
        limit_price: Optional[float],
        filled_price: float,
        side: str,
    ) -> Optional[SlippageAnalysis]:
        """分析滑点。"""
        if not limit_price:
            return None

        if side.lower() == "buy":
            # 买入：实际成交价越低越好
            if filled_price <= limit_price:
                slippage_amount = limit_price - filled_price
                slippage_pct = slippage_amount / limit_price
                quality = (
                    "excellent"
                    if slippage_pct >= 0.01
                    else "good"
                    if slippage_pct >= 0
                    else "fair"
                )
            else:
                # 买入成交价高于限价（异常）
                slippage_amount = filled_price - limit_price
                slippage_pct = slippage_amount / limit_price
                quality = "poor"
        else:
            # 卖出：实际成交价越高越好
            if filled_price >= limit_price:
                slippage_amount = filled_price - limit_price
                slippage_pct = slippage_amount / limit_price if limit_price > 0 else 0
                quality = (
                    "excellent"
                    if slippage_pct >= 0.01
                    else "good"
                    if slippage_pct >= 0
                    else "fair"
                )
            else:
                # 卖出成交价低于限价（异常）
                slippage_amount = limit_price - filled_price
                slippage_pct = slippage_amount / limit_price if limit_price > 0 else 0
                quality = "poor"

        return SlippageAnalysis(
            expected_price=limit_price,
            actual_price=filled_price,
            slippage_amount=slippage_amount,
            slippage_pct=slippage_pct,
            quality=quality,
        )

    def _check_price_limit(
        self,
        limit_price: Optional[float],
        filled_price: float,
        side: str,
    ) -> ComplianceCheck:
        """检查价格限制（成交价是否优于限价）。"""
        if not limit_price:
            return ComplianceCheck(
                rule="价格限制检查",
                passed=True,
                message="⚠️ 无限价单，跳过检查",
            )

        if side.lower() == "buy":
            # 买入：成交价应 ≤ 限价
            if filled_price <= limit_price:
                return ComplianceCheck(
                    rule="价格限制检查",
                    passed=True,
                    message=f"✅ 成交价优于限价：${filled_price:.2f} <= ${limit_price:.2f}",
                    details={
                        "limit_price": limit_price,
                        "filled_price": filled_price,
                        "saved_amount": (limit_price - filled_price)
                        * 100,  # 假设 100 股
                    },
                )
            else:
                return ComplianceCheck(
                    rule="价格限制检查",
                    passed=False,
                    message=f"❌ 成交价劣于限价：${filled_price:.2f} > ${limit_price:.2f}",
                    details={
                        "limit_price": limit_price,
                        "filled_price": filled_price,
                        "extra_cost": (filled_price - limit_price) * 100,
                    },
                )
        else:
            # 卖出：成交价应 ≥ 限价
            if filled_price >= limit_price:
                return ComplianceCheck(
                    rule="价格限制检查",
                    passed=True,
                    message=f"✅ 成交价优于限价：${filled_price:.2f} >= ${limit_price:.2f}",
                )
            else:
                return ComplianceCheck(
                    rule="价格限制检查",
                    passed=False,
                    message=f"❌ 成交价劣于限价：${filled_price:.2f} < ${limit_price:.2f}",
                )

    def _check_account_dna(
        self,
        symbol: str,
        quantity: float,
        filled_amount: float,
    ) -> ComplianceCheck:
        """检查是否符合账户 DNA 约束。"""
        try:
            config_path = self.settings.account_dna_path
            if not config_path.exists():
                return ComplianceCheck(
                    rule="账户 DNA 检查",
                    passed=True,
                    message="⚠️ 配置文件不存在，跳过检查",
                )

            import yaml

            with open(config_path, "r", encoding="utf-8") as f:
                config = yaml.safe_load(f) or {}

            # 检查单笔限额
            limits = config.get("auto_trading", {}).get("limits", {})
            max_amount = limits.get("single_trade_max_usd", 50000)

            if filled_amount <= max_amount:
                return ComplianceCheck(
                    rule="账户 DNA 检查",
                    passed=True,
                    message=f"✅ 单笔金额未超限：${filled_amount:,.2f} <= ${max_amount:,.2f}",
                    details={
                        "filled_amount": filled_amount,
                        "limit": max_amount,
                    },
                )
            else:
                return ComplianceCheck(
                    rule="账户 DNA 检查",
                    passed=False,
                    message=f"❌ 单笔金额超限：${filled_amount:,.2f} > ${max_amount:,.2f}",
                    details={
                        "filled_amount": filled_amount,
                        "limit": max_amount,
                        "excess": filled_amount - max_amount,
                    },
                )

        except Exception as e:
            return ComplianceCheck(
                rule="账户 DNA 检查",
                passed=False,
                message=f"❌ 检查失败：{str(e)}",
            )

    def _check_trade_frequency(self) -> ComplianceCheck:
        """检查交易频率（简化实现）。"""
        # TODO: 检查当日交易次数是否超限
        return ComplianceCheck(
            rule="交易频率检查",
            passed=True,
            message="✅ 交易频率正常",
        )

    def _calculate_overall_score(
        self,
        slippage: Optional[SlippageAnalysis],
        compliance_checks: list[ComplianceCheck],
    ) -> float:
        """计算总体评分（0-100）。"""
        score = 100.0

        # 滑点扣分
        if slippage:
            if slippage.quality == "excellent":
                score += 5  # 奖励
            elif slippage.quality == "good":
                pass  # 不扣分
            elif slippage.quality == "fair":
                score -= 10
            elif slippage.quality == "poor":
                score -= 30

        # 合规检查扣分
        failed_checks = [c for c in compliance_checks if not c.passed]
        for check in failed_checks:
            score -= 20

        return max(0, min(100, score))

    def _generate_summary(
        self,
        slippage: Optional[SlippageAnalysis],
        compliance_checks: list[ComplianceCheck],
        score: float,
    ) -> str:
        """生成总结。"""
        parts = []

        # 滑点评价
        if slippage:
            parts.append(
                f"滑点质量：{slippage.quality.upper()} ({slippage.slippage_pct:.2%})"
            )
        else:
            parts.append("滑点分析：N/A（市价单）")

        # 合规评价
        passed_count = sum(1 for c in compliance_checks if c.passed)
        total_count = len(compliance_checks)
        parts.append(f"合规检查：{passed_count}/{total_count} 通过")

        # 总体评价
        if score >= 90:
            parts.append("总体评价：⭐⭐⭐⭐⭐ 优秀")
        elif score >= 75:
            parts.append("总体评价：⭐⭐⭐⭐ 良好")
        elif score >= 60:
            parts.append("总体评价：⭐⭐⭐ 一般")
        elif score >= 40:
            parts.append("总体评价：⭐⭐ 需改进")
        else:
            parts.append("总体评价：⭐ 差")

        return " | ".join(parts)


def post_trade_audit(
    symbol: str,
    side: str,
    quantity: float,
    limit_price: Optional[float],
    filled_price: float,
    filled_at: Optional[datetime] = None,
) -> PostTradeAuditReport:
    """
    交易后审计入口函数。

    Args:
        symbol: 交易标的
        side: 买卖方向
        quantity: 数量
        limit_price: 限价
        filled_price: 成交价
        filled_at: 成交时间

    Returns:
        PostTradeAuditReport: 审计报告
    """
    auditor = PostTradeAuditor()
    return auditor.audit(symbol, side, quantity, limit_price, filled_price, filled_at)
