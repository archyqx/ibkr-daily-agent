import uuid
from datetime import datetime, timezone

import pytest

from libs.policy.gates import PortfolioSnapshot, Position, TradeProposal
from libs.policy.loader import load_policy
from libs.schemas.odds import Odds
from services.risk_engine.engine import (
    DEFAULT_SECTOR_MAP,
    RiskEngine,
    compute_sector_exposure,
)


@pytest.fixture
def policy():
    return load_policy()


@pytest.fixture
def normal_snapshot():
    return PortfolioSnapshot(
        nav=100_000,
        cash=40_000,
        mode="normal",
        positions=[
            Position(
                symbol="QQQ", notional=30_000, pct=30, sector="Technology", beta=1.2
            ),
            Position(
                symbol="XLF", notional=20_000, pct=20, sector="Financials", beta=1.0
            ),
            Position(
                symbol="SGOV", notional=10_000, pct=10, sector="Fixed Income", beta=0.0
            ),
        ],
    )


@pytest.fixture
def tech_heavy_snapshot():
    return PortfolioSnapshot(
        nav=100_000,
        cash=35_000,
        mode="normal",
        positions=[
            Position(
                symbol="AAPL", notional=35_000, pct=35, sector="Technology", beta=1.2
            ),
            Position(
                symbol="MSFT", notional=35_000, pct=35, sector="Technology", beta=1.1
            ),
            Position(symbol="XLE", notional=10_000, pct=10, sector="Energy", beta=1.0),
        ],
    )


@pytest.fixture
def defensive_snapshot():
    return PortfolioSnapshot(
        nav=100_000,
        cash=40_000,
        mode="defensive",
        positions=[
            Position(
                symbol="QQQ", notional=40_000, pct=40, sector="Technology", beta=1.2
            ),
            Position(
                symbol="SGOV", notional=20_000, pct=20, sector="Fixed Income", beta=0.0
            ),
        ],
    )


@pytest.fixture
def sample_odds():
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
        drivers={"signal": "neutral"},
        used_evidence_ids=[uuid.uuid4()],
        created_at=datetime.now(timezone.utc),
    )


@pytest.fixture
def sample_proposal():
    return TradeProposal(
        symbol="AAPL",
        side="buy",
        size_type="portfolio_pct",
        size_value=3.0,
        limit_price=180.0,
        thesis="财报后动量延续",
        invalidation="跌破20日均线",
        time_horizon_days=10,
        tags=[],
    )


class TestComputeSectorExposure:
    def test_basic_aggregation(self):
        positions = [
            Position(
                symbol="AAPL", notional=20_000, pct=20, sector="Technology", beta=1.2
            ),
            Position(
                symbol="MSFT", notional=30_000, pct=30, sector="Technology", beta=1.1
            ),
            Position(symbol="XLE", notional=50_000, pct=50, sector="Energy", beta=1.0),
        ]

        summary = compute_sector_exposure(positions)

        assert summary["exposure_pct"]["Technology"] == 50.0
        assert summary["exposure_pct"]["Energy"] == 50.0

    def test_top_sector_identification(self):
        positions = [
            Position(
                symbol="AAPL", notional=70_000, pct=70, sector="Technology", beta=1.2
            ),
            Position(symbol="XLE", notional=30_000, pct=30, sector="Energy", beta=1.0),
        ]

        summary = compute_sector_exposure(positions)

        assert summary["top_sector"] == "Technology"
        assert summary["top_weight_pct"] == 70.0

    def test_concentration_warning_when_over_40pct(self):
        positions = [
            Position(
                symbol="AAPL", notional=70_000, pct=70, sector="Technology", beta=1.2
            ),
            Position(symbol="XLE", notional=30_000, pct=30, sector="Energy", beta=1.0),
        ]

        summary = compute_sector_exposure(positions)

        assert summary["warnings"]
        assert "40%" in summary["warnings"][0]

    def test_no_warning_when_balanced(self):
        positions = [
            Position(
                symbol="AAPL", notional=40_000, pct=40, sector="Technology", beta=1.2
            ),
            Position(symbol="XLE", notional=30_000, pct=30, sector="Energy", beta=1.0),
            Position(
                symbol="XLF", notional=30_000, pct=30, sector="Financials", beta=1.0
            ),
        ]

        summary = compute_sector_exposure(positions)

        assert summary["warnings"] == []

    def test_empty_positions(self):
        summary = compute_sector_exposure([])

        assert summary["exposure_pct"] == {}
        assert summary["top_sector"] is None
        assert summary["warnings"] == []

    def test_custom_sector_map(self):
        positions = [
            Position(symbol="FOO", notional=50_000, pct=50, sector=None, beta=1.0),
            Position(symbol="BAR", notional=50_000, pct=50, sector=None, beta=1.0),
        ]
        custom_map = {"FOO": "Alt Tech", "BAR": "Alt Energy"}

        summary = compute_sector_exposure(positions, custom_map)

        assert summary["exposure_pct"]["Alt Tech"] == 50.0
        assert summary["exposure_pct"]["Alt Energy"] == 50.0

    def test_fallback_to_default_sector_map(self):
        positions = [
            Position(symbol="AAPL", notional=60_000, pct=60, sector=None, beta=1.2),
            Position(symbol="XLF", notional=40_000, pct=40, sector=None, beta=1.0),
        ]

        summary = compute_sector_exposure(positions)

        assert "Technology" in summary["exposure_pct"]
        assert "Financials" in summary["exposure_pct"]
        assert DEFAULT_SECTOR_MAP["AAPL"] == "Technology"


class TestRiskEngine:
    def test_evaluate_returns_risk_evaluation(
        self, policy, normal_snapshot, sample_odds, sample_proposal
    ):
        engine = RiskEngine(policy)

        evaluation = engine.evaluate(sample_odds, normal_snapshot, sample_proposal)

        assert evaluation.gate_result is not None
        assert evaluation.sector_exposure is not None
        assert evaluation.correlation_summary is not None

    def test_normal_mode_allows(
        self, policy, normal_snapshot, sample_odds, sample_proposal
    ):
        engine = RiskEngine(policy)

        evaluation = engine.evaluate(sample_odds, normal_snapshot, sample_proposal)

        assert evaluation.gate_result.allowed is True
        assert evaluation.gate_result.hard_blocks == []

    def test_defensive_mode_blocks(
        self, policy, defensive_snapshot, sample_odds, sample_proposal
    ):
        engine = RiskEngine(policy)

        evaluation = engine.evaluate(sample_odds, defensive_snapshot, sample_proposal)

        assert evaluation.gate_result.allowed is False
        assert any(
            "risk_mode_disallow_new_positions" in item
            for item in evaluation.gate_result.hard_blocks
        )

    def test_correlation_warnings_appended(
        self, policy, tech_heavy_snapshot, sample_odds, sample_proposal
    ):
        engine = RiskEngine(policy)

        evaluation = engine.evaluate(sample_odds, tech_heavy_snapshot, sample_proposal)

        assert evaluation.correlation_summary.warnings
        assert any(
            "相关性风险偏高" in item for item in evaluation.gate_result.soft_blocks
        )

    def test_evaluate_without_proposal(self, policy, normal_snapshot, sample_odds):
        engine = RiskEngine(policy)

        evaluation = engine.evaluate(sample_odds, normal_snapshot, proposal=None)

        assert evaluation.proposal is not None
        assert evaluation.proposal.symbol == "SPY"

    def test_odds_to_default_proposal_buy(self, policy, sample_odds):
        engine = RiskEngine(policy)

        proposal = engine._odds_to_default_proposal(sample_odds)

        assert proposal.side == "buy"

    def test_odds_to_default_proposal_sell(self, policy, sample_odds):
        engine = RiskEngine(policy)
        down_odds = sample_odds.model_copy(update={"direction": "down"})

        proposal = engine._odds_to_default_proposal(down_odds)

        assert proposal.side == "sell"

    def test_chase_high_soft_block(self, policy, normal_snapshot, sample_odds):
        engine = RiskEngine(policy)
        high_impact_odds = sample_odds.model_copy(
            update={"direction": "up", "impact_score": 90}
        )

        evaluation = engine.evaluate(high_impact_odds, normal_snapshot, proposal=None)

        assert any(
            "chase_high_detector" in item for item in evaluation.gate_result.soft_blocks
        )
