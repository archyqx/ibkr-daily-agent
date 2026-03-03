"""报告生成器 — Markdown 格式日报。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any
from uuid import UUID

from libs.schemas.odds import Odds


@dataclass
class ReportGenerator:
    """日报生成器（MVP 阶段）。"""

    def generate(
        self,
        report_date: date,
        facts: list[dict[str, Any]],
        odds_list: list[Odds],
        risk_notes: list[str],
        playbook_suggestions: list[str],
    ) -> str:
        """生成 Markdown 格式日报。"""
        lines = [
            f"# Daily Brief — {report_date.isoformat()}",
            "",
        ]

        if facts:
            lines.append("## Facts (Tier S/A)")
            for fact in facts:
                evidence_id = fact.get("evidence_id", "unknown")
                lines.append(f"- {fact.get('title', 'N/A')} [evidence:{evidence_id}]")
            lines.append("")

        if odds_list:
            lines.append("## Odds Summary")
            for odds in odds_list:
                lines.append(
                    f"- Event {odds.event_id}: direction={odds.direction}, confidence={odds.confidence:.0%}"
                )
            lines.append("")

        if risk_notes:
            lines.append("## Risk Notes")
            for note in risk_notes:
                lines.append(f"- {note}")
            lines.append("")

        if playbook_suggestions:
            lines.append("## Playbook Suggestions")
            for suggestion in playbook_suggestions:
                lines.append(f"- {suggestion}")
            lines.append("")

        lines.extend(
            [
                "---",
                f"*Generated: {date.today().isoformat()}*",
            ]
        )

        return "\n".join(lines)
