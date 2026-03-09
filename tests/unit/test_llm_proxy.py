"""CLIProxyClient 单元测试。"""

from pathlib import Path

from libs.llm.proxy import CLIProxyClient
from libs.llm.schemas import LLMMessage, LLMRequest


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
        stdout = (
            '{"provider":"openai","model":"gpt-4o-mini","text":"ok","usage":{"input_tokens":1}}'
        )
        stderr = ""

    monkeypatch.setattr("libs.llm.proxy.subprocess.run", lambda *a, **k: DummyProc())
    resp = client.complete(req)

    assert resp.text == "ok"
    assert resp.model == "gpt-4o-mini"


def test_cli_proxy_complete_raises_when_cli_fails(monkeypatch):
    """CLI 返回非零退出码时抛出 RuntimeError。"""
    from libs.llm.proxy import CLIProxyClient
    from libs.llm.schemas import LLMMessage, LLMRequest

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
        raise AssertionError("should raise RuntimeError")
    except RuntimeError as e:
        assert "boom" in str(e)


def test_llm_public_exports_are_simplified():
    """libs.llm 只导出简化后的公共 API。"""
    import libs.llm as llm

    assert "CLIProxyClient" in llm.__all__
    assert "LLMRequest" in llm.__all__
    assert "LLMResponse" in llm.__all__
    assert "estimate_tokens" in llm.__all__
    assert "BudgetManager" not in llm.__all__
    assert "RateLimiter" not in llm.__all__


def test_removed_llm_modules_are_not_importable():
    """已删除的旧 LLM 模块不可导入。"""
    import importlib

    removed = [
        "libs.llm.router",
        "libs.llm.budget",
        "libs.llm.rate_limit",
        "libs.llm.registry",
        "libs.llm.ledger",
        "libs.llm.stubs",
    ]

    for name in removed:
        try:
            importlib.import_module(name)
            raise AssertionError(f"{name} should be removed")
        except ModuleNotFoundError:
            pass


def test_legacy_llm_config_files_removed():
    """旧版 LLM 配置文件已删除。"""
    assert not Path("configs/llm_providers.yaml").exists()
    assert not Path("configs/model_routing.yaml").exists()


def test_repo_no_llm_usage_functions():
    """libs/db/repo.py 中不再包含 LLM usage 相关函数。"""
    content = Path("libs/db/repo.py").read_text(encoding="utf-8")
    assert "def insert_llm_usage(" not in content
    assert "def aggregate_llm_spend(" not in content


def test_db_init_no_llm_usage_exports():
    """libs/db/__init__.py 中不再导出 LLM usage 相关符号。"""
    content = Path("libs/db/__init__.py").read_text(encoding="utf-8")
    assert "insert_llm_usage" not in content
    assert "aggregate_llm_spend" not in content


def test_legacy_llm_unit_tests_removed():
    """旧版 LLM 单元测试文件已删除。"""
    assert not Path("tests/unit/test_router_selection.py").exists()
    assert not Path("tests/unit/test_budget_manager.py").exists()
