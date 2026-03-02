from __future__ import annotations

from typing import Iterable, List

from libs.quality.flags import QualityFlag


def flag_evidence_quality(items: Iterable[object]) -> List[QualityFlag]:
    # TODO: implement real checks on evidence credibility and conflicts
    return []


def flag_marketdata_quality(meta: Iterable[object]) -> List[QualityFlag]:
    # TODO: implement checks on delayed/stale market data
    return []
