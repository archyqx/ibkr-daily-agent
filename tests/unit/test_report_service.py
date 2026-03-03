"""报告生成器单元测试。"""

from datetime import date
from uuid import uuid4

from libs.schemas.odds import Odds
from services.report_service.generator import ReportGenerator


def test_generate_empty_report():
    gen = ReportGenerator()
    md = gen.generate(
        report_date=date(2026, 3, 3),
        facts=[],
        odds_list=[],
        risk_notes=[],
        playbook_suggestions=[],
    )
    assert "# Daily Brief — 2026-03-03" in md


def test_generate_with_facts():
    gen = ReportGenerator()
    facts = [{"title": "Test Fact", "evidence_id": str(uuid4())}]

    md = gen.generate(
        report_date=date(2026, 3, 3),
        facts=facts,
        odds_list=[],
        risk_notes=[],
        playbook_suggestions=[],
    )

    assert "## Facts" in md
    assert "Test Fact" in md


def test_generate_with_risk_notes():
    gen = ReportGenerator()

    md = gen.generate(
        report_date=date(2026, 3, 3),
        facts=[],
        odds_list=[],
        risk_notes=["High correlation warning"],
        playbook_suggestions=[],
    )

    assert "## Risk Notes" in md
    assert "High correlation warning" in md
