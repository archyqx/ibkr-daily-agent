from __future__ import annotations

import re
from collections.abc import Iterable

from libs.schemas.report import ReportItem

EVIDENCE_MARKER_PATTERN = re.compile(r"\[evidence:[^\]]+\]", re.IGNORECASE)


def validate_report_items(items: Iterable[ReportItem]) -> None:
    for item in items:
        if not item.evidence_ids:
            raise ValueError(f"Report item {item.item_id} missing evidence_ids")


def validate_claim_has_citation_marker(claim: str) -> None:
    if not EVIDENCE_MARKER_PATTERN.search(claim):
        raise ValueError("Claim text must include an [evidence:...] marker")
