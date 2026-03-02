from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, Optional, Tuple

from libs.llm.ledger import daily_spend, insert_llm_usage, monthly_spend
from libs.llm.registry import get_provider, load_providers
from libs.llm.schemas import LLMRequest, LLMResponse
from libs.llm.token_estimator import estimate_tokens


class BudgetError(Exception):
    pass

def _db_dump(model) -> dict:
    # pydantic v2
    return model.model_dump(mode="json")

def _utc_now():
    return datetime.now(timezone.utc)

class BudgetManager:
    def __init__(self, provider_registry: Optional[Dict[str, object]] = None):
        self.registry = provider_registry or load_providers()

    def _get_provider_entry(self, name: str) -> Dict[str, object]:
        entry = get_provider(name, self.registry)
        if not entry:
            raise BudgetError(f"Provider {name} not found in registry")
        return entry

    def estimate_cost(self, req: LLMRequest) -> Tuple[int, float]:
        provider_entry = self._get_provider_entry(req.provider)
        price_table = provider_entry.get("price_table_usd_per_1k_tokens", {}) or {}
        input_price = float(price_table.get("input", 0) or 0)
        output_price = float(price_table.get("output", 0) or 0)

        est_input_tokens = estimate_tokens(req.messages)
        est_output_tokens = int(req.max_tokens or 0)
        est_cost = ((est_input_tokens * input_price) + (est_output_tokens * output_price)) / 1000.0
        return est_input_tokens, est_cost

    def pre_authorize(self, req: LLMRequest) -> None:
        provider_entry = self._get_provider_entry(req.provider)
        budgets = provider_entry.get("budgets", {}) or {}
        per_req_limit = budgets.get("per_request_budget_usd")
        daily_limit = budgets.get("daily_budget_usd")
        monthly_limit = budgets.get("monthly_budget_usd")

        est_input_tokens, est_cost = self.estimate_cost(req)

        if per_req_limit is not None and est_cost > float(per_req_limit):
            raise BudgetError(f"Per-request budget exceeded for provider {req.provider}")

        if daily_limit is not None:
            spend_today = sum(daily_spend(req.provider).values())
            if spend_today + est_cost > float(daily_limit):
                raise BudgetError(f"Daily budget exceeded for provider {req.provider}")

        if monthly_limit is not None:
            spend_month = sum(monthly_spend(req.provider).values())
            if spend_month + est_cost > float(monthly_limit):
                raise BudgetError(f"Monthly budget exceeded for provider {req.provider}")

        # store estimated usage for visibility (actuals can overwrite later)
        insert_llm_usage(
            provider=req.provider,
            model=req.model or "",
            task=req.task,
            input_tokens=est_input_tokens,
            output_tokens=req.max_tokens,
            estimated_cost_usd=est_cost,
            actual_cost_usd=None,
            request_meta=_db_dump(req),
            response_meta=None,
            ts=_utc_now(),
        )

    def record_usage(self, resp: LLMResponse, task: Optional[str] = None, input_tokens: Optional[int] = None, output_tokens: Optional[int] = None) -> None:
        insert_llm_usage(
            provider=resp.provider,
            model=resp.model,
            task=task,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            estimated_cost_usd=None,
            actual_cost_usd=None,
            request_meta=None,
            response_meta=_db_dump(resp),
            ts=_utc_now(),
        )
