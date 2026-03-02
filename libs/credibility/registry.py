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
        return {"sources": []}
    with registry_path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {"sources": []}


def _domain_in_list(domain: str, candidates: Iterable[str]) -> bool:
    domain_lower = domain.lower()
    return any(domain_lower.endswith(item.lower()) for item in candidates)


def get_source(domain: str, registry: Optional[Dict[str, object]] = None) -> Optional[Dict[str, object]]:
    registry = registry or load_registry()
    for source in registry.get("sources", []):
        domains = source.get("domains") or []
        if domain and _domain_in_list(domain, domains):
            return source
    return None


def infer_tier(domain: str, source_name: Optional[str], source_type: Optional[str], registry: Optional[Dict[str, object]] = None) -> tuple[str, str]:
    registry = registry or load_registry()
    source_entry = get_source(domain, registry=registry)
    if source_entry and source_entry.get("enabled", True):
        return source_entry.get("tier_default", "C"), "registry_match"

    fallback_by_source = {
        "regulator": "S",
        "exchange": "S",
        "company_ir": "S",
        "filing": "A",
        "media": "B",
        "social": "C",
    }
    tier = fallback_by_source.get(source_type or "", "C")
    return tier, "fallback_by_source"


def infer_credibility(evidence: Evidence) -> str:
    source_entry = get_source(evidence.domain)
    if source_entry and source_entry.get("enabled", True):
        return source_entry.get("tier_default", evidence.cred_tier)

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
