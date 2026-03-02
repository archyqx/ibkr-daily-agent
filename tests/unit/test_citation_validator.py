import uuid
from datetime import datetime, timezone

import pytest

from libs.schemas.report import ReportItem
from libs.validators import validate_report_items


def make_item(evidence_ids):
    return ReportItem(
        item_id=uuid.uuid4(),
        report_id=uuid.uuid4(),
        section="facts",
        title="sample",
        claim="[evidence:123] something",
        tickers=[],
        evidence_ids=evidence_ids,
        created_at=datetime.now(timezone.utc),
    )


def test_report_item_requires_evidence():
    with pytest.raises(ValueError):
        validate_report_items([make_item([])])


def test_report_item_with_evidence_passes():
    validate_report_items([make_item([uuid.uuid4()])])
