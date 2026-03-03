from __future__ import annotations

from pathlib import Path

import pytest

from apps.console.run_daily import (
    generate_report_md,
    parse_args,
    run_daily,
    stub_odds,
    stub_portfolio_snapshot,
)
from services.risk_engine import RiskEngine


class TestParseArgs:
    def test_required_date(self):
        args = parse_args(["--date", "2026-03-03"])

        assert args.date == "2026-03-03"

    def test_skip_ingest_flag(self):
        args = parse_args(["--date", "2026-03-03", "--skip-ingest"])

        assert args.skip_ingest is True

    def test_custom_output_dir(self, tmp_path: Path):
        args = parse_args(
            ["--date", "2026-03-03", "--output-dir", str(tmp_path / "custom-out")]
        )

        assert args.output_dir == str(tmp_path / "custom-out")

    def test_missing_date_raises_system_exit(self):
        with pytest.raises(SystemExit):
            parse_args([])


class TestStubs:
    def test_stub_odds_returns_valid_odds(self):
        odds = stub_odds()

        assert odds.direction == "neutral"
        assert 0 <= odds.p_up <= 1
        assert 0 <= odds.p_down <= 1
        assert 0 <= odds.p_neutral <= 1
        assert odds.used_evidence_ids

    def test_stub_portfolio_snapshot_shape(self):
        snapshot = stub_portfolio_snapshot()

        assert snapshot.nav > 0
        assert snapshot.cash >= 0
        assert snapshot.positions
        assert {position.symbol for position in snapshot.positions} == {
            "QQQ",
            "SPY",
            "SGOV",
        }


class TestGenerateReportMd:
    def test_report_contains_expected_sections(self):
        odds = stub_odds()
        snapshot = stub_portfolio_snapshot()
        proposal = RiskEngine()._odds_to_default_proposal(odds)
        evaluation = RiskEngine().evaluate(
            odds=odds, snapshot=snapshot, proposal=proposal
        )

        report = generate_report_md("2026-03-03", odds, evaluation, snapshot)

        assert "2026-03-03" in report
        assert "## Odds Summary" in report
        assert "## Gate Result" in report
        assert "## Sector Exposure" in report
        assert "## Positions" in report
        assert "QQQ" in report
        assert "SPY" in report
        assert "SGOV" in report


class TestRunDaily:
    def test_run_daily_end_to_end(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        monkeypatch.setenv("POSTGRES_HOST", "localhost")

        report_path = run_daily(
            [
                "--date",
                "2026-03-03",
                "--skip-ingest",
                "--output-dir",
                str(tmp_path),
            ]
        )

        assert report_path.exists()
        assert report_path == tmp_path / "2026-03-03" / "report.md"

    def test_invalid_date_raises_value_error(self):
        with pytest.raises(ValueError):
            run_daily(["--date", "2026/03/03", "--skip-ingest"])

    def test_creates_nested_output_dir(self, tmp_path: Path):
        output_root = tmp_path / "deep" / "nested" / "out"

        report_path = run_daily(
            [
                "--date",
                "2026-03-03",
                "--skip-ingest",
                "--output-dir",
                str(output_root),
            ]
        )

        assert output_root.exists()
        assert report_path.exists()
