from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from libs.policy.gates import (
    GateResult,
    PortfolioSnapshot,
    Position,
    TradeProposal,
    run_pretrade_gate,
)
from libs.policy.loader import load_policy
from libs.policy.schemas import Policy
from libs.schemas.odds import Odds


DEFAULT_SECTOR_MAP: Dict[str, str] = {
    "AAPL": "Technology",
    "MSFT": "Technology",
    "NVDA": "Technology",
    "GOOGL": "Technology",
    "AMZN": "Consumer Discretionary",
    "META": "Communication Services",
    "QQQ": "Technology",
    "SPY": "Broad Market",
    "SGOV": "Fixed Income",
    "TLT": "Fixed Income",
    "XLE": "Energy",
    "XLF": "Financials",
    "XLV": "Healthcare",
}


@dataclass
class CorrelationSummary:
    avg_pairwise_corr: Optional[float]
    warnings: List[str] = field(default_factory=list)


@dataclass
class RiskEvaluation:
    gate_result: GateResult
    sector_exposure: dict
    correlation_summary: CorrelationSummary
    proposal: TradeProposal


def compute_sector_exposure(
    positions: List[Position], sector_map: Optional[Dict[str, str]] = None
) -> dict:
    if not positions:
        return {
            "exposure_pct": {},
            "top_sector": None,
            "top_weight_pct": 0.0,
            "warnings": [],
        }

    merged_sector_map = {**DEFAULT_SECTOR_MAP, **(sector_map or {})}
    raw_exposure: Dict[str, float] = {}

    total_pct = sum(max(float(position.pct), 0.0) for position in positions)
    if total_pct > 0:
        for position in positions:
            sector = (
                position.sector
                or merged_sector_map.get(position.symbol)
                or "Unknown"
            )
            raw_exposure[sector] = raw_exposure.get(sector, 0.0) + max(
                float(position.pct), 0.0
            )
        exposure_pct = {
            sector: round((weight / total_pct) * 100, 2)
            for sector, weight in raw_exposure.items()
        }
    else:
        total_notional = sum(max(float(position.notional), 0.0) for position in positions)
        if total_notional <= 0:
            return {
                "exposure_pct": {},
                "top_sector": None,
                "top_weight_pct": 0.0,
                "warnings": [],
            }
        for position in positions:
            sector = (
                position.sector
                or merged_sector_map.get(position.symbol)
                or "Unknown"
            )
            raw_exposure[sector] = raw_exposure.get(sector, 0.0) + max(
                float(position.notional), 0.0
            )
        exposure_pct = {
            sector: round((weight / total_notional) * 100, 2)
            for sector, weight in raw_exposure.items()
        }

    top_sector, top_weight_pct = max(exposure_pct.items(), key=lambda item: item[1])
    warnings: List[str] = []
    if top_weight_pct > 40.0:
        warnings.append(
            f"行业集中度偏高：{top_sector} 占比 {top_weight_pct:.2f}%（阈值 40%）"
        )

    return {
        "exposure_pct": exposure_pct,
        "top_sector": top_sector,
        "top_weight_pct": top_weight_pct,
        "warnings": warnings,
    }


class RiskEngine:
    def __init__(
        self,
        policy: Optional[Policy] = None,
        sector_map: Optional[Dict[str, str]] = None,
    ) -> None:
        self.policy = policy or load_policy()
        self.sector_map = sector_map or {}

    def evaluate(
        self,
        odds: Odds,
        snapshot: PortfolioSnapshot,
        proposal: Optional[TradeProposal] = None,
    ) -> RiskEvaluation:
        resolved_proposal = proposal or self._odds_to_default_proposal(odds)
        gate_result = run_pretrade_gate(self.policy, resolved_proposal, snapshot)

        sector_exposure = compute_sector_exposure(snapshot.positions, self.sector_map)
        correlation_summary = self._build_correlation_summary(snapshot, sector_exposure)

        if correlation_summary.warnings:
            gate_result.soft_blocks.extend(correlation_summary.warnings)
            gate_result.requires_ack.append("correlation_exposure")

        return RiskEvaluation(
            gate_result=gate_result,
            sector_exposure=sector_exposure,
            correlation_summary=correlation_summary,
            proposal=resolved_proposal,
        )

    def _odds_to_default_proposal(self, odds: Odds) -> TradeProposal:
        side = "sell" if odds.direction == "down" else "buy"
        tags: List[str] = []
        if odds.impact_score >= 80 and odds.direction == "up":
            tags.append("chase")
        return TradeProposal(
            symbol="SPY",
            side=side,
            size_type="portfolio_pct",
            size_value=2.0,
            thesis=f"基于 odds.direction={odds.direction} 的默认提案",
            invalidation="与方向判断相反时退出",
            time_horizon_days=5,
            tags=tags,
        )

    def _build_correlation_summary(
        self, snapshot: PortfolioSnapshot, sector_exposure: dict
    ) -> CorrelationSummary:
        warnings: List[str] = []
        top_weight = float(sector_exposure.get("top_weight_pct", 0.0))
        top_sector = sector_exposure.get("top_sector")

        if len(snapshot.positions) < 2:
            return CorrelationSummary(avg_pairwise_corr=None, warnings=warnings)

        avg_pairwise_corr = 0.35
        if top_weight >= 60.0 and top_sector:
            avg_pairwise_corr = 0.78
            warnings.append(
                f"相关性风险偏高：{top_sector} 行业过度集中，估算平均相关性 {avg_pairwise_corr:.2f}"
            )

        return CorrelationSummary(
            avg_pairwise_corr=avg_pairwise_corr,
            warnings=warnings,
        )
