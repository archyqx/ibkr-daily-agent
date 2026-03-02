import pytest

from libs.llm.budget import BudgetError, BudgetManager
from libs.llm.schemas import LLMMessage, LLMRequest


def test_budget_manager_blocks_over_per_request(monkeypatch):
    registry = {
        "providers": [
            {
                "name": "test",
                "price_table_usd_per_1k_tokens": {"input": 1.0, "output": 0.0},
                "budgets": {"per_request_budget_usd": 0.01, "daily_budget_usd": 1.0, "monthly_budget_usd": 10.0},
            }
        ]
    }

    # prevent DB writes/lookups
    monkeypatch.setattr("libs.llm.budget.daily_spend", lambda provider=None: {})
    monkeypatch.setattr("libs.llm.budget.monthly_spend", lambda provider=None: {})
    monkeypatch.setattr("libs.llm.budget.insert_llm_usage", lambda **kwargs: None)

    mgr = BudgetManager(registry)
    req = LLMRequest(provider="test", model="m1", messages=[LLMMessage(role="user", content="x" * 1000)])

    with pytest.raises(BudgetError):
        mgr.pre_authorize(req)
