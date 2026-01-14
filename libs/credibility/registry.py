from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Dict, Iterable, Optional

import yaml

from libs.schemas.evidence import Evidence

BASE_DIR = Path(__file__).resolve().parents[2]
DEFAULT_SOURCES_PATH = BASE_DIR / "sources" / "sources.yaml"


@lru_cache(maxsize=1)
def load_registry(path: Optional[Path] = None) -> Dict[str, object]:
    registry_path = Path(path) if path else DEFAULT_SOURCES_PATH
    if not registry_path.exists():
        return {"tier_s_allow_domains": [], "tier_a_allow_domains": [], "tier_b_sources": {}, "tier_c_sources": {}}
    with registry_path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def _domain_in_list(domain: str, candidates: Iterable[str]) -> bool:
    domain_lower = domain.lower()
    return any(domain_lower.endswith(item.lower()) for item in candidates)


def infer_credibility(evidence: Evidence) -> str:
    registry = load_registry()
    tier_s = registry.get("tier_s_allow_domains", []) or []
    tier_a = registry.get("tier_a_allow_domains", []) or []

    if evidence.domain and _domain_in_list(evidence.domain, tier_s):
        return "S"
    if evidence.domain and _domain_in_list(evidence.domain, tier_a):
        return "A"

    fallback_by_source = {
        "regulator": "S",
        "exchange": "S",
        "company_ir": "S",
        "filing": "A",
        "media": "B",
        "social": "C",
    }
    return fallback_by_source.get(evidence.source_type, evidence.cred_tier)


def is_hard_fact(evidence: Evidence) -> bool:
    return infer_credibility(evidence) in {"S", "A"}
