from __future__ import annotations

from libs.credibility.registry import infer_credibility, load_registry
from libs.schemas import Evidence


def ensure_credibility(evidence: Evidence) -> Evidence:
    registry = load_registry()
    tier = infer_credibility(evidence)
    evidence.cred_tier = tier
    if not evidence.domain:
        raise ValueError("evidence.domain required for credibility inference")
    return evidence
