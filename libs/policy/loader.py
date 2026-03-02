from __future__ import annotations

from pathlib import Path
from typing import Optional

import yaml

from libs.policy.schemas import Policy

BASE_DIR = Path(__file__).resolve().parents[2]
DEFAULT_POLICY_PATH = BASE_DIR / "configs" / "account_dna.yaml"


def load_policy(path: Optional[Path] = None) -> Policy:
    policy_path = Path(path) if path else DEFAULT_POLICY_PATH
    if not policy_path.exists():
        raise FileNotFoundError(f"Policy YAML not found: {policy_path}")
    try:
        raw = yaml.safe_load(policy_path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ValueError(f"Failed to parse policy YAML at {policy_path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise ValueError(f"Policy YAML must be a mapping at top-level: {policy_path}")
    try:
        return Policy.model_validate(raw)
    except Exception as exc:  # broad to surface validation details
        raise ValueError(f"Policy validation failed for {policy_path}: {exc}") from exc
