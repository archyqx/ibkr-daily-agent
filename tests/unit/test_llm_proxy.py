"""CLIProxyClient 单元测试。"""

from libs.llm.schemas import LLMMessage, LLMRequest
from libs.llm.proxy import CLIProxyClient


def test_cli_proxy_complete_returns_llm_response(monkeypatch):
    """正常调用返回 LLMResponse。"""
    req = LLMRequest(
        provider="openai",
        model="gpt-4o-mini",
        messages=[LLMMessage(role="user", content="hello")],
    )

    client = CLIProxyClient(command=["fake-cli"])

    class DummyProc:
        returncode = 0
        stdout = '{"provider":"openai","model":"gpt-4o-mini","text":"ok","usage":{"input_tokens":1}}'
        stderr = ""

    monkeypatch.setattr("libs.llm.proxy.subprocess.run", lambda *a, **k: DummyProc())
    resp = client.complete(req)

    assert resp.text == "ok"
    assert resp.model == "gpt-4o-mini"


def test_cli_proxy_complete_raises_when_cli_fails(monkeypatch):
    """CLI 返回非零退出码时抛出 RuntimeError。"""
    from libs.llm.schemas import LLMMessage, LLMRequest
    from libs.llm.proxy import CLIProxyClient

    req = LLMRequest(
        provider="openai",
        model="gpt-4o-mini",
        messages=[LLMMessage(role="user", content="hello")],
    )

    class DummyProc:
        returncode = 1
        stdout = ""
        stderr = "boom"

    monkeypatch.setattr("libs.llm.proxy.subprocess.run", lambda *a, **k: DummyProc())

    client = CLIProxyClient(command=["fake-cli"])
    try:
        client.complete(req)
        assert False, "should raise RuntimeError"
    except RuntimeError as e:
        assert "boom" in str(e)
