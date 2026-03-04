from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Literal, Optional
from uuid import uuid4

import yaml
from pydantic import BaseModel

from libs.account.account_type_mapper import AccountTypeMapper
from libs.db import repo as db_repo
from libs.policy.gates import (
    GateResult,
    PortfolioSnapshot,
    Position as GatePosition,
    TradeProposal,
    run_pretrade_gate,
)
from libs.policy.schemas import Policy
from libs.schemas.gate_audit import GateEvaluation


@dataclass
class ComplianceCheckResult:
    """合规检查结果。"""

    order_id: str
    symbol: str
    side: str
    quantity: float

    # 检查状态
    passed: bool
    hard_blocks: list[str] = field(default_factory=list)
    soft_blocks: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    # 影响分析
    pre_trade_snapshot: Optional[dict] = None
    post_trade_estimate: Optional[dict] = None
    position_impact: Optional[dict] = None

    # DNA 约束
    dna_violations: list[str] = field(default_factory=list)
    account_type_rules: list[str] = field(default_factory=list)

    # 决策建议
    recommendation: str = ""  # allow / block / review
    confidence: float = 1.0


dna_compliance_service_instance: Optional["DNAComplianceService"] = None


def get_dna_compliance_service() -> "DNAComplianceService":
    """获取 DNA 合规服务单例。"""
    global dna_compliance_service_instance
    if dna_compliance_service_instance is None:
        dna_compliance_service_instance = DNAComplianceService()
    return dna_compliance_service_instance


class DNAComplianceService:
    """DNA 合规检查服务。"""

    def __init__(self, config_path: str = "configs/account_dna.yaml"):
        self.config_path = config_path
        self._policy: Optional[Policy] = None
        self._account_mapper = AccountTypeMapper(config_path)
        self._load_policy()

    def _load_policy(self) -> None:
        """加载 DNA 策略配置。"""
        try:
            with open(self.config_path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
            self._policy = Policy.model_validate(data)
        except Exception:
            self._policy = None

    def check_order(
        self,
        order_id: str,
        symbol: str,
        side: str,  # buy / sell
        quantity: float,
        price: float,
        account_id: str,
        current_positions: list[dict],
        current_cash: float,
        nav: float,
        tags: Optional[list[str]] = None,
    ) -> ComplianceCheckResult:
        """检查订单是否符合 DNA 规则。"""
        if self._policy is None:
            return ComplianceCheckResult(
                order_id=order_id,
                symbol=symbol,
                side=side,
                quantity=quantity,
                passed=True,
                warnings=["DNA 策略未加载，跳过合规检查"],
            )

        # 解析账户类型
        account_info = self._account_mapper.resolve_account_type(account_id)
        view_config = account_info.view_config

        # 构建交易提案
        notional = quantity * price
        portfolio_pct = (notional / nav * 100) if nav > 0 else 0.0

        # 类型转换：str → Literal['buy', 'sell']
        literal_side: Literal["buy", "sell"] = "buy" if side == "buy" else "sell"

        proposal = TradeProposal(
            symbol=symbol,
            side=literal_side,
            size_type="portfolio_pct",
            size_value=portfolio_pct,
            limit_price=price,
            thesis=f"{side.upper()} {symbol} based on strategy",
            invalidation="manual override",
            time_horizon_days=30 if account_info.account_type == "long_term" else 3,
            tags=tags or [],
        )

        # 构建投资组合快照
        positions = [
            GatePosition(
                symbol=p.get("symbol", ""),
                notional=p.get("market_value", 0),
                pct=(p.get("market_value", 0) / nav * 100) if nav > 0 else 0,
                sector=p.get("sector"),
                beta=p.get("beta"),
            )
            for p in current_positions
        ]

        snapshot = PortfolioSnapshot(
            nav=nav,
            cash=current_cash,
            positions=positions,
            mode="normal",  # TODO: 根据市场状态动态调整
        )

        # 运行预交易门控检查
        gate_result = run_pretrade_gate(self._policy, proposal, snapshot)

        # 应用账户类型特定规则
        account_rules_passed, account_violations = self._check_account_type_rules(
            account_info.account_type,
            proposal,
            snapshot,
            view_config.max_beta if view_config else 1.0,
        )

        # 计算交易后估计
        post_nav = nav + (notional if side == "buy" else -notional)
        new_position_value = sum(
            p.notional for p in positions if p.symbol == symbol
        ) + (notional if side == "buy" else -notional)
        new_position_pct = (new_position_value / post_nav * 100) if post_nav > 0 else 0

        # 合并结果
        all_hard_blocks = gate_result.hard_blocks + account_violations
        all_soft_blocks = gate_result.soft_blocks

        passed = (
            gate_result.allowed and account_rules_passed and len(all_hard_blocks) == 0
        )

        # 生成建议
        if not passed:
            recommendation = "block"
        elif all_soft_blocks:
            recommendation = "review"
        else:
            recommendation = "allow"

        # Gate 结果持久化
        try:
            gate_evaluation = GateEvaluation(
                gate_id=uuid4(),
                policy_version="v0.1.3",
                account_id=account_id,
                symbol=symbol,
                side=literal_side,
                quantity=quantity,
                notional=notional,
                passed=passed,
                hard_blocks=all_hard_blocks,
                soft_blocks=all_soft_blocks,
                mode=snapshot.mode,
                triggered_at=datetime.now(timezone.utc),
            )
            db_repo.insert_gate_evaluation(gate_evaluation.model_dump(mode="json"))
        except Exception as e:
            # 持久化失败不阻断交易，仅记录错误
            import logging

            logger = logging.getLogger(__name__)
            logger.error(f"Gate 评估入库失败：{e}")

        return ComplianceCheckResult(
            order_id=order_id,
            symbol=symbol,
            side=side,
            quantity=quantity,
            passed=passed,
            hard_blocks=all_hard_blocks,
            soft_blocks=all_soft_blocks,
            warnings=[],
            pre_trade_snapshot={
                "nav": nav,
                "cash": current_cash,
                "position_count": len(positions),
            },
            post_trade_estimate={
                "nav": post_nav,
                "new_position_pct": new_position_pct,
                "cash_after": current_cash - notional
                if side == "buy"
                else current_cash + notional,
            },
            position_impact={
                "symbol": symbol,
                "current_notional": sum(
                    p.notional for p in positions if p.symbol == symbol
                ),
                "proposed_notional": notional,
                "new_total": new_position_value,
            },
            dna_violations=account_violations,
            account_type_rules=[
                f"max_beta: {view_config.max_beta}" if view_config else "",
                f"allowed_sides: {view_config.allowed_sides}" if view_config else "",
            ],
            recommendation=recommendation,
            confidence=1.0 if passed else 0.0,
        )

    def _check_account_type_rules(
        self,
        account_type: str,
        proposal: TradeProposal,
        snapshot: PortfolioSnapshot,
        max_beta: float,
    ) -> tuple[bool, list[str]]:
        """检查账户类型特定规则。"""
        violations = []

        view_config = self._account_mapper.get_view_for_type(account_type)
        if not view_config:
            return True, []

        # 检查允许的操作类型
        if proposal.side not in view_config.allowed_sides:
            violations.append(f"{account_type} 账户不允许 {proposal.side} 操作")

        # Beta 检查（简化版，实际应从持仓计算）
        # TODO: 实现完整的组合 Beta 计算

        return len(violations) == 0, violations

    def generate_compliance_report(
        self, result: ComplianceCheckResult
    ) -> dict[str, Any]:
        """生成合规检查报告。"""
        return {
            "order_id": result.order_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "status": "PASS" if result.passed else "FAIL",
            "summary": {
                "symbol": result.symbol,
                "side": result.side,
                "quantity": result.quantity,
                "recommendation": result.recommendation,
            },
            "checks": {
                "hard_blocks": result.hard_blocks,
                "soft_blocks": result.soft_blocks,
                "dna_violations": result.dna_violations,
            },
            "impact": result.position_impact,
            "audit_trail": {
                "pre_trade": result.pre_trade_snapshot,
                "post_trade_estimate": result.post_trade_estimate,
            },
        }


# 便捷函数
def check_order_compliance(
    order_id: str,
    symbol: str,
    side: str,
    quantity: float,
    price: float,
    account_id: str,
    current_positions: list[dict],
    current_cash: float,
    nav: float,
    tags: Optional[list[str]] = None,
) -> ComplianceCheckResult:
    """便捷函数：检查订单合规性。"""
    service = get_dna_compliance_service()
    return service.check_order(
        order_id=order_id,
        symbol=symbol,
        side=side,
        quantity=quantity,
        price=price,
        account_id=account_id,
        current_positions=current_positions,
        current_cash=current_cash,
        nav=nav,
        tags=tags,
    )
