from __future__ import annotations

import pytest

from libs.llm.proxy import MultiProviderProxyClient
from libs.llm.schemas import LLMMessage, LLMRequest


def test_llm_provider_config_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    from libs.tradingagents_adapter.llm_providers import LLMProviderConfig

    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.delenv("OPENAI_MODEL", raising=False)

    config = LLMProviderConfig.from_env()

    assert config.provider == "openai"
    assert config.model == "gpt-4o-mini"


def test_multi_provider_proxy_client_uses_openai_command(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import json

    from libs.tradingagents_adapter.llm_providers import LLMProviderConfig

    req = LLMRequest(
        provider="openai",
        model="gpt-4o-mini",
        messages=[LLMMessage(role="user", content="hello")],
    )
    config = LLMProviderConfig(provider="openai", model="gpt-4o-mini")
    captured: list[str] = []

    class DummyProc:
        returncode: int = 0
        stdout: str = json.dumps(
            {"provider": "openai", "model": "gpt-4o-mini", "text": "ok", "usage": {}}
        )
        stderr: str = ""

    def fake_run(command: list[str], *_args: object, **_kwargs: object) -> DummyProc:
        captured.extend(command)
        return DummyProc()

    monkeypatch.setattr("libs.llm.proxy.subprocess.run", fake_run)

    client = MultiProviderProxyClient(config=config)
    _ = client.complete(req)

    assert captured == ["openai", "api", "chat.completions.create", "-m", "gpt-4o-mini"]
