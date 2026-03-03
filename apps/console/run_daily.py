from __future__ import annotations

import argparse
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from libs.logging_utils import get_logger
from libs.policy.gates import PortfolioSnapshot, Position, TradeProposal
from libs.schemas.odds import Odds
from libs.settings import get_settings
from services.risk_engine import RiskEngine
from services.risk_engine.engine import RiskEvaluation

logger = get_logger(__name__, service="run_daily")


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    settings = get_settings()
    parser = argparse.ArgumentParser(
        description="Workflow A: M1 Pre-Trade Gate 最小闭环"
    )
    parser.add_argument("--date", required=True, help="交易日期，格式 YYYY-MM-DD")
    parser.add_argument("--skip-ingest", action="store_true", help="跳过 ingest 步骤")
    parser.add_argument(
        "--output-dir",
        default=settings.output_dir,
        help="输出根目录，默认读取 settings.output_dir",
    )
    return parser.parse_args(argv)


def stub_ingest() -> list[dict[str, object]]:
    return []


def stub_odds() -> Odds:
    now = datetime.now(timezone.utc)
    return Odds(
        odds_id=uuid.uuid4(),
        event_id=uuid.uuid4(),
        model_version="mvp-v1",
        horizon="1d",
        direction="neutral",
        p_up=0.33,
        p_down=0.33,
        p_neutral=0.34,
        impact_score=45,
        confidence=0.6,
        drivers={"source": "stub"},
        used_evidence_ids=[uuid.uuid4()],
        created_at=now,
    )


def stub_portfolio_snapshot() -> PortfolioSnapshot:
    return PortfolioSnapshot(
        nav=100_000,
        cash=40_000,
        mode="normal",
        positions=[
            Position(
                symbol="QQQ", notional=25_000, pct=25, sector="Technology", beta=1.2
            ),
            Position(
                symbol="SPY", notional=25_000, pct=25, sector="Broad Market", beta=1.0
            ),
            Position(
                symbol="SGOV", notional=10_000, pct=10, sector="Fixed Income", beta=0.0
            ),
        ],
    )


def _default_proposal() -> TradeProposal:
    return TradeProposal(
        symbol="AAPL",
        side="buy",
        size_type="portfolio_pct",
        size_value=3.0,
        limit_price=180.0,
        thesis="中性信号下执行最小仓位试探",
        invalidation="跌破关键支撑后撤出",
        time_horizon_days=5,
        tags=[],
    )


def generate_report_md(
    trade_date: str,
    odds: Odds,
    evaluation: RiskEvaluation,
    snapshot: PortfolioSnapshot,
) -> str:
    lines = [
        f"# Daily Report - {trade_date}",
        "",
        "## Odds Summary",
        f"- direction: {odds.direction}",
        f"- confidence: {odds.confidence:.2f}",
        f"- p_up/p_down/p_neutral: {odds.p_up:.2f}/{odds.p_down:.2f}/{odds.p_neutral:.2f}",
        "",
        "## Gate Result",
        f"- allowed: {evaluation.gate_result.allowed}",
        f"- mode: {evaluation.gate_result.mode}",
        f"- reason: {evaluation.gate_result.reason}",
        f"- hard_blocks: {evaluation.gate_result.hard_blocks}",
        f"- soft_blocks: {evaluation.gate_result.soft_blocks}",
        "",
        "## Sector Exposure",
        f"- top_sector: {evaluation.sector_exposure['top_sector']}",
        f"- top_weight_pct: {evaluation.sector_exposure['top_weight_pct']:.2f}",
        f"- exposure_pct: {evaluation.sector_exposure['exposure_pct']}",
        f"- warnings: {evaluation.sector_exposure['warnings']}",
        "",
        "## Positions",
    ]
    for position in snapshot.positions:
        lines.append(
            f"- {position.symbol}: pct={position.pct:.2f}, notional={position.notional:.2f}, sector={position.sector}"
        )
    lines.append("")
    return "\n".join(lines)


def run_daily(argv: Optional[List[str]] = None) -> Path:
    args = parse_args(argv)
    datetime.strptime(args.date, "%Y-%m-%d")

    if not args.skip_ingest:
        ingest_rows = stub_ingest()
        logger.info("ingest completed rows=%s", len(ingest_rows))

    odds = stub_odds()
    snapshot = stub_portfolio_snapshot()
    proposal = _default_proposal()

    engine = RiskEngine()
    evaluation = engine.evaluate(odds=odds, snapshot=snapshot, proposal=proposal)

    report_md = generate_report_md(args.date, odds, evaluation, snapshot)
    output_root = Path(args.output_dir)
    output_dir = output_root / args.date
    output_dir.mkdir(parents=True, exist_ok=True)
    report_path = output_dir / "report.md"
    report_path.write_text(report_md, encoding="utf-8")

    logger.info("report written path=%s", str(report_path))
    return report_path


def main() -> None:
    run_daily()


if __name__ == "__main__":
    main()
