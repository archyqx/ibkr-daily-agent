from __future__ import annotations

from libs.credibility.registry import infer_tier, load_registry

HARD_FACT_TIERS = {"S", "A"}


def infer_cred_tier(domain: str, source_name: str, source_type: str, sources_registry: dict[str, object] | None = None) -> tuple[str, str]:
    registry = sources_registry or load_registry()
    tier, reason = infer_tier(domain, source_name, source_type, registry)
    return tier, reason


def is_hard_fact(tier: str) -> bool:
    return tier in HARD_FACT_TIERS
