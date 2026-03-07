from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field

from libs.policy.schemas import Policy


class TradeProposal(BaseModel):
    symbol: str
    side: Literal["buy", "sell"]
    size_type: Literal["shares", "notional", "portfolio_pct"]
    size_value: float
    limit_price: Optional[float] = None
    thesis: str
    invalidation: str
    time_horizon_days: int
    tags: List[str] = Field(default_factory=list)


class Position(BaseModel):
    symbol: str
    notional: float
    pct: float
    sector: Optional[str] = None
    beta: Optional[float] = None


class PortfolioSnapshot(BaseModel):
    nav: float
    cash: float
    positions: List[Position] = Field(default_factory=list)
    mode: Literal["normal", "defensive", "de_risk"] = "normal"


@dataclass
class GateResult:
    allowed: bool
    hard_blocks: List[str] = field(default_factory=list)
    soft_blocks: List[str] = field(default_factory=list)
    requires_ack: List[str] = field(default_factory=list)
    requires_event_plan: List[str] = field(default_factory=list)
    mode: Literal["normal", "defensive", "de_risk"] = "normal"
    reason: str = ""


def cash_ratio_below_min(policy: Policy, snapshot: PortfolioSnapshot) -> Optional[str]:
    min_cash_ratio = 0.0
    try:
        min_cash_ratio = float(policy.dna.constraints.max_net_exposure_pct)
    except Exception:
        min_cash_ratio = 0.0
    if snapshot.nav <= 0:
        return None
    cash_ratio = (snapshot.cash / snapshot.nav) * 100
    if cash_ratio < (100 - min_cash_ratio):
        return f"cash_ratio {cash_ratio:.2f}% below minimum for exposure cap"
    return None


def exceeds_max_single_position(
    policy: Policy, proposal: TradeProposal, snapshot: PortfolioSnapshot
) -> Optional[str]:
    max_single = policy.dna.constraints.max_single_position_pct

    def proposed_pct() -> float:
        if proposal.size_type == "portfolio_pct":
            return proposal.size_value
        if proposal.size_type == "notional" and snapshot.nav > 0:
            return (proposal.size_value / snapshot.nav) * 100
        return 0.0

    current_pct = next(
        (p.pct for p in snapshot.positions if p.symbol == proposal.symbol), 0.0
    )
    total_pct = current_pct + proposed_pct()
    if total_pct > max_single:
        return f"position pct {total_pct:.2f}% exceeds max {max_single}%"
    return None


def risk_mode_disallow_new_positions(snapshot: PortfolioSnapshot) -> Optional[str]:
    if snapshot.mode in {"defensive", "de_risk"}:
        return f"new positions blocked in mode {snapshot.mode}"
    return None


def chase_high_detector(proposal: TradeProposal) -> Optional[str]:
    if "chase" in [tag.lower() for tag in proposal.tags]:
        return "proposal flagged as chase_high by tag"
    return None


def falling_knife_detector(proposal: TradeProposal) -> Optional[str]:
    if "falling_knife" in [tag.lower() for tag in proposal.tags]:
        return "proposal flagged as falling_knife by tag"
    return None


def check_gross_exposure(policy: Policy, snapshot: PortfolioSnapshot) -> Optional[str]:
    """检查总暴露限制。"""
    constraints = policy.dna.constraints
    current_gross = sum(p.notional for p in snapshot.positions if p.notional > 0)
    gross_limit = (constraints.max_gross_exposure_pct / 100.0) * snapshot.nav

    if current_gross > gross_limit:
        return f"总暴露 {current_gross / snapshot.nav * 100:.1f}% > {constraints.max_gross_exposure_pct}%"
    return None


def check_net_exposure(policy: Policy, snapshot: PortfolioSnapshot) -> Optional[str]:
    """检查净暴露限制。"""
    constraints = policy.dna.constraints
    current_long = sum(p.notional for p in snapshot.positions if p.notional > 0)
    current_short = sum(abs(p.notional) for p in snapshot.positions if p.notional < 0)
    current_net = current_long - current_short

    net_limit = (constraints.max_net_exposure_pct / 100.0) * snapshot.nav

    if abs(current_net) > net_limit:
        return f"净暴露 {current_net / snapshot.nav * 100:.1f}% > {constraints.max_net_exposure_pct}%"
    return None


def check_earnings_window(
    symbol: str, days_window: int = 5
) -> tuple[bool, Optional[str]]:
    """检查是否在财报窗口期内。

    TODO: 集成真实财报日历数据源
    当前返回 False（不阻断）
    """
    # TODO: 实现真实财报日历检查
    # 需要集成 OpenBB 或其他财报数据源
    return False, None


def earnings_within_days(proposal: TradeProposal, days: int = 2) -> Optional[str]:
    """检查是否在财报窗口期内。"""
    in_window, message = check_earnings_window(proposal.symbol, days)
    if in_window:
        return message
    return None


def check_topup_frequency_by_asset_class(
    policy: Policy,
    proposal: TradeProposal,
    snapshot: PortfolioSnapshot,
    last_trades: Optional[List[dict]] = None,
) -> Optional[str]:
    """检查补仓频率是否违反资产类别限制。

    Args:
        policy: 策略配置
        proposal: 交易提案
        snapshot: 组合快照
        last_trades: 历史交易记录（用于频率检查）

    Returns:
        如果违反限制则返回原因字符串，否则返回 None
    """
    from datetime import datetime, timedelta

    topup_rules = policy.pretrade_gate.asset_class_topup_rules

    if not topup_rules or not topup_rules.enabled:
        return None

    symbol = proposal.symbol
    asset_group_map = topup_rules.symbol_to_asset_group

    # 获取标的所属资产类别
    asset_group = asset_group_map.get(symbol)
    if not asset_group:
        return None  # 未配置资产类别，跳过检查

    # 找到对应的规则
    rule = next(
        (r for r in topup_rules.rules if r.asset_group == asset_group),
        None,
    )
    if not rule:
        return None  # 无对应规则，跳过检查

    # 如果是卖出操作，不检查补仓频率
    if proposal.side == "sell":
        return None

    # 检查历史交易频率
    if last_trades:
        now = datetime.now()

        # 检查最小间隔
        if rule.min_interval_days > 0:
            for trade in last_trades:
                if trade.get("symbol") == symbol and trade.get("side") == "buy":
                    trade_time = trade.get("executed_at")
                    if isinstance(trade_time, datetime):
                        days_since = (now - trade_time).days
                        if days_since < rule.min_interval_days:
                            return f"{asset_group} 补仓间隔过短：{days_since}天 < {rule.min_interval_days}天"

        # 检查每周次数
        if rule.max_times_per_week:
            week_ago = now - timedelta(days=7)
            weekly_buys = sum(
                1
                for trade in last_trades
                if trade.get("symbol") == symbol
                and trade.get("side") == "buy"
                and isinstance(trade.get("executed_at"), datetime)
                and trade["executed_at"] >= week_ago
            )
            if weekly_buys >= rule.max_times_per_week:
                return f"{asset_group} 每周补仓次数超限：{weekly_buys} >= {rule.max_times_per_week}"

        # 检查每月次数
        if rule.max_times_per_month:
            month_ago = now - timedelta(days=30)
            monthly_buys = sum(
                1
                for trade in last_trades
                if trade.get("symbol") == symbol
                and trade.get("side") == "buy"
                and isinstance(trade.get("executed_at"), datetime)
                and trade["executed_at"] >= month_ago
            )
            if monthly_buys >= rule.max_times_per_month:
                return f"{asset_group} 每月补仓次数超限：{monthly_buys} >= {rule.max_times_per_month}"

    return None


def run_pretrade_gate(
    policy: Policy, proposal: TradeProposal, snapshot: PortfolioSnapshot
) -> GateResult:
    hard_blocks: List[str] = []
    soft_blocks: List[str] = []
    requires_ack: List[str] = []
    requires_event_plan: List[str] = []

    checks = {
        "cash_ratio_below_min": cash_ratio_below_min(policy, snapshot),
        "exceeds_max_single_position": exceeds_max_single_position(
            policy, proposal, snapshot
        ),
        "risk_mode_disallow_new_positions": risk_mode_disallow_new_positions(snapshot),
        "chase_high_detector": chase_high_detector(proposal),
        "falling_knife_detector": falling_knife_detector(proposal),
        "earnings_within_days": earnings_within_days(proposal),
        "check_gross_exposure": check_gross_exposure(policy, snapshot),
        "check_net_exposure": check_net_exposure(policy, snapshot),
        "check_topup_frequency_by_asset_class": check_topup_frequency_by_asset_class(
            policy, proposal, snapshot
        ),
    }

    for name, result in checks.items():
        if name in policy.pretrade_gate.hard_blocks and result:
            hard_blocks.append(f"{name}: {result}")
        elif name in policy.pretrade_gate.soft_blocks and result:
            soft_blocks.append(f"{name}: {result}")
            requires_ack.append(name)
        elif name in policy.pretrade_gate.confirmations and result:
            requires_event_plan.append(name)

    allowed = len(hard_blocks) == 0
    mode = snapshot.mode
    reason = "blocked" if not allowed else "passed"
    return GateResult(
        allowed=allowed,
        hard_blocks=hard_blocks,
        soft_blocks=soft_blocks,
        requires_ack=requires_ack,
        requires_event_plan=requires_event_plan,
        mode=mode,
        reason=reason,
    )
