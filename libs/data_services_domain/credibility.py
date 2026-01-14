from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, Tuple
from uuid import uuid4

from libs.credibility.registry import infer_credibility, load_registry
from libs.schemas.evidence import Evidence

HARD_FACT_TIERS = {"S", "A"}


def infer_cred_tier(domain: str, source_name: str, source_type: str, sources_registry: Dict[str, object] | None = None) -> Tuple[str, str]:
    registry = sources_registry or load_registry()
    dummy_evidence = Evidence(
        evidence_id=uuid4(),
        event_id=uuid4(),
        source_name=source_name,
        source_type=source_type,
        cred_tier="C",
        url="http://example.com",
        url_canonical=None,
        domain=domain,
        title=None,
        snippet=None,
        published_at=None,
        retrieved_at=datetime.now(timezone.utc),
        content_hash="dummy",
        http_status=None,
        etag=None,
        last_modified=None,
        quote_spans=None,
    )
    tier = infer_credibility(dummy_evidence)
    reason = "registry_match" if registry else "fallback_by_source"
    return tier, reason


def is_hard_fact(tier: str) -> bool:
    return tier in HARD_FACT_TIERS
