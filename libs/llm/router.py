from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from libs.llm.budget import BudgetError, BudgetManager
from libs.llm.rate_limit import RateLimiter
from libs.llm.registry import get_provider, load_providers
from libs.llm.schemas import LLMRequest
import yaml
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
DEFAULT_ROUTING_PATH = BASE_DIR / "configs" / "model_routing.yaml"


@dataclass
class Selection:
    provider: str
    model: str
    notes: List[str] = field(default_factory=list)


def _load_routing(path: Optional[Path] = None) -> Dict[str, object]:
    routing_path = Path(path) if path else DEFAULT_ROUTING_PATH
    if not routing_path.exists():
        return {"tasks": []}
    with routing_path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {"tasks": []}


def _find_task_config(task: str, routing: Dict[str, object]) -> Optional[Dict[str, object]]:
    for entry in routing.get("tasks", []):
        if entry.get("task_name") == task:
            return entry
    return None


def choose_provider_model(task: str, context_meta: Optional[Dict[str, object]] = None, registry: Optional[Dict[str, object]] = None) -> Selection:
    routing = _load_routing()
    providers = registry or load_providers()
    task_cfg = _find_task_config(task, routing)
    if not task_cfg:
        raise ValueError(f"No routing config for task {task}")

    default_provider = task_cfg.get("default_provider")
    default_model = task_cfg.get("default_model") or _resolve_task_model(default_provider, task, providers)
    fallback_providers = task_cfg.get("fallback_providers", []) or []
    escalation_rules = task_cfg.get("escalation_rules", {}) or {}

    limiter = RateLimiter(providers)
    budget_mgr = BudgetManager(providers)
    notes: List[str] = []

    candidate_providers = [p for p in [default_provider] + fallback_providers if p]
    for provider in candidate_providers:
        model = default_model if provider == default_provider else _resolve_task_model(provider, task, providers) or default_model
        req = LLMRequest(provider=provider, model=model, messages=context_meta.get("messages", []) if context_meta else [])

        est_tokens = budget_mgr.estimate_cost(req)[0]
        if not limiter.allow_request(provider, est_tokens):
            notes.append(f"{provider} blocked by rate limits")
            continue

        try:
            budget_mgr.pre_authorize(req)
            notes.append(f"{provider} approved by budget")
            return Selection(provider=provider, model=model, notes=notes)
        except BudgetError as exc:
            notes.append(f"{provider} budget blocked: {exc}")
            continue

    raise BudgetError("All providers blocked by budget or rate limits")


def _resolve_task_model(provider: str, task: str, providers: Dict[str, object]) -> Optional[str]:
    entry = get_provider(provider, providers)
    if not entry:
        return None
    task_models = entry.get("default_task_models", {}) or {}
    return task_models.get(task) or entry.get("default_model")
