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
from services.odds_engine.engine import OddsEngine
from services.report_service.generator import ReportGenerator
from services.risk_engine import RiskEngine
from services.risk_engine.engine import RiskEvaluation

logger = get_logger(__name__, service="run_daily")


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    settings = get_settings()
    parser = argparse.ArgumentParser(description="IBKR Daily Agent - 每日端到端编排")
    parser.add_argument("--date", required=True, help="交易日期，格式 YYYY-MM-DD")
    parser.add_argument("--skip-ingest", action="store_true", help="跳过 ingest 步骤")
    parser.add_argument(
        "--output-dir",
        default=settings.output_dir,
        help="输出根目录，默认读取 settings.output_dir",
    )
    return parser.parse_args(argv)


def ingest_sample_data() -> list[dict[str, object]]:
    """真实数据摄入示例（从预置 sample 获取数据）。"""
    try:
        sample_path = Path(__file__).parent / "ingest_sample.py"
        if sample_path.exists():
            import importlib.util

            spec = importlib.util.spec_from_file_location("ingest_sample", sample_path)
            if spec and spec.loader:
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                if hasattr(module, "load_sample_data"):
                    return module.load_sample_data()
    except Exception as e:
        logger.warning("Failed to load sample data: %s", e)
    return []


def compute_odds(event_id: uuid.UUID, evidence_ids: list[uuid.UUID]) -> Odds:
    """调用真实 OddsEngine 计算 odds。"""
    engine = OddsEngine()
    return engine.compute(event_id, evidence_ids)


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
    """调用真实 ReportGenerator 生成报告。"""
    gen = ReportGenerator()

    facts = [
        {
            "title": f"Position {p.symbol}: {p.pct:.1f}%",
            "evidence_id": str(uuid.uuid4()),
        }
        for p in snapshot.positions
    ]

    risk_notes = []
    if evaluation.correlation_summary.warnings:
        risk_notes.extend(evaluation.correlation_summary.warnings)
    if evaluation.gate_result.soft_blocks:
        risk_notes.extend(evaluation.gate_result.soft_blocks)

    playbook_suggestions = []
    if odds.direction == "up" and odds.confidence >= 0.6:
        playbook_suggestions.append("trend_follow: QQQ/SPY trend following")
    if odds.direction == "neutral":
        playbook_suggestions.append("cash_parking: Consider SGOV for cash parking")

    return gen.generate(
        report_date=datetime.strptime(trade_date, "%Y-%m-%d").date(),
        facts=facts,
        odds_list=[odds],
        risk_notes=risk_notes,
        playbook_suggestions=playbook_suggestions,
    )


def run_daily(argv: Optional[List[str]] = None) -> Path:
    args = parse_args(argv)
    datetime.strptime(args.date, "%Y-%m-%d")

    if not args.skip_ingest:
        ingest_rows = ingest_sample_data()
        logger.info("ingest completed rows=%s", len(ingest_rows))

    event_id = uuid.uuid4()
    evidence_ids = [uuid.uuid4()]
    odds = compute_odds(event_id, evidence_ids)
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
