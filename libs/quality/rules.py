from __future__ import annotations

from collections.abc import Iterable

from libs.quality.flags import QualityFlag


def flag_evidence_quality(items: Iterable[object]) -> list[QualityFlag]:
    # TODO: implement real checks on evidence credibility and conflicts
    return []


def flag_marketdata_quality(meta: Iterable[object]) -> list[QualityFlag]:
    # TODO: implement checks on delayed/stale market data
    return []
