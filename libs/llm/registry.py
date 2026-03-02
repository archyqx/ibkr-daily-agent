from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Dict, Optional

import yaml

BASE_DIR = Path(__file__).resolve().parents[2]
DEFAULT_PROVIDERS_PATH = BASE_DIR / "configs" / "llm_providers.yaml"


@lru_cache(maxsize=1)
def load_providers(path: Optional[Path] = None) -> Dict[str, object]:
    providers_path = Path(path) if path else DEFAULT_PROVIDERS_PATH
    if not providers_path.exists():
        return {"providers": []}
    with providers_path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {"providers": []}


def get_provider(name: str, registry: Optional[Dict[str, object]] = None) -> Optional[Dict[str, object]]:
    reg = registry or load_providers()
    for provider in reg.get("providers", []):
        if provider.get("name") == name:
            return provider
    return None


def resolve_default_model(provider_name: str) -> Optional[str]:
    provider = get_provider(provider_name)
    if not provider:
        return None
    return provider.get("default_model")
