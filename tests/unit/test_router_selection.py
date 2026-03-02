from libs.llm import router
from libs.llm.schemas import LLMRequest, LLMMessage


class DummyBudgetManager:
    def __init__(self, registry=None):
        self.registry = registry

    def estimate_cost(self, req: LLMRequest):
        return 1, 0.0

    def pre_authorize(self, req: LLMRequest):
        if req.provider == "p1":
            from libs.llm.budget import BudgetError

            raise BudgetError("blocked")
        return None


def test_router_uses_fallback_when_default_blocked(monkeypatch):
    monkeypatch.setattr(router, "BudgetManager", DummyBudgetManager)
    monkeypatch.setattr(router.RateLimiter, "allow_request", lambda self, provider, est: True)

    routing_config = {
        "tasks": [
            {
                "task_name": "summarize",
                "default_provider": "p1",
                "default_model": "m1",
                "fallback_providers": ["p2"],
            }
        ]
    }
    monkeypatch.setattr(router, "_load_routing", lambda: routing_config)

    providers = {"providers": [{"name": "p1", "default_model": "m1"}, {"name": "p2", "default_model": "m2"}]}

    selection = router.choose_provider_model("summarize", {"messages": [LLMMessage(role="user", content="hi")]}, providers)
    assert selection.provider == "p2"
