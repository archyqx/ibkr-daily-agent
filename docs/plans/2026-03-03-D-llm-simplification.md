# 工作流 D（LLM 模块简化）实施计划

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 将 `libs/llm` 收敛为「Schema + Token Estimator + CLI Proxy」最小可用形态，移除多余路由/预算/记账逻辑并保持单元测试可通过。

**Architecture:** 采用渐进式 TDD：先新增/调整测试锁定目标行为，再做最小实现或删除，最后通过 `pytest tests/unit/` 做回归验证。DB 层仅移除 Python 仓储方法与导出，不做任何 SQL DDL 变更（`llm_usage` 表保留）。整个改造不引入新依赖，仅使用标准库 `subprocess` 与现有 Pydantic schema。

**Tech Stack:** Python 3.11, pytest, Pydantic v2, 标准库 `subprocess`

---

## 范围与约束

- 必做范围（对应设计文档工作流 D）：
  - 新增 `libs/llm/proxy.py`（`CLIProxyClient`，`complete` 通过 `subprocess` 调用 CLI）
  - 删除 6 个文件：`libs/llm/router.py`、`libs/llm/budget.py`、`libs/llm/rate_limit.py`、`libs/llm/registry.py`、`libs/llm/ledger.py`、`libs/llm/stubs.py`
  - 删除 2 个配置：`configs/llm_providers.yaml`、`configs/model_routing.yaml`
  - 重写 `libs/llm/__init__.py`，只导出 `CLIProxyClient`、`LLMRequest`、`LLMResponse`、`estimate_tokens`
  - 修改 `libs/db/repo.py`，移除 `insert_llm_usage`、`aggregate_llm_spend`
  - 修改 `libs/db/__init__.py`，移除上述导出
  - 删除 2 个测试：`tests/unit/test_router_selection.py`、`tests/unit/test_budget_manager.py`
  - 新增 `tests/unit/test_llm_proxy.py` 基本测试
  - 运行 `pytest tests/unit/` 验证
- 明确禁止：
  - 不新增外部依赖
  - 不删除 `llm_usage` 数据库表（不创建迁移、不执行 DDL）
  - 不改动本计划外业务逻辑

## 实施顺序（与四大工作流设计一致）

1. 先做代理客户端与其测试（确保新主路径可用）
2. 再删 LLM 旧模块/配置/旧测试与导出
3. 最后清理 DB repo 暴露面并执行全量单测

---

### Task 1: 新增 CLI Proxy 基线测试（先失败）

**Files:**
- Create: `tests/unit/test_llm_proxy.py`
- Reference: `libs/llm/schemas.py`

**Step 1: Write the failing test**

```python
from libs.llm.schemas import LLMMessage, LLMRequest
from libs.llm.proxy import CLIProxyClient


def test_cli_proxy_complete_returns_llm_response(monkeypatch):
    # 当前阶段预期失败：proxy 模块尚不存在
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
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/unit/test_llm_proxy.py::test_cli_proxy_complete_returns_llm_response -v`
Expected: FAIL，报错 `ModuleNotFoundError: No module named 'libs.llm.proxy'`

**Step 3: Write minimal implementation**

- 暂只创建文件与类骨架，先不做完整逻辑（让失败从“缺文件”推进到“行为不符”）

```python
# libs/llm/proxy.py
from libs.llm.schemas import LLMRequest, LLMResponse


class CLIProxyClient:
    def __init__(self, command: list[str]):
        self.command = command

    def complete(self, req: LLMRequest) -> LLMResponse:
        raise NotImplementedError
```

**Step 4: Run test to verify it still fails for behavior**

Run: `pytest tests/unit/test_llm_proxy.py::test_cli_proxy_complete_returns_llm_response -v`
Expected: FAIL，报错 `NotImplementedError`

**Step 5: Commit**

```bash
git add tests/unit/test_llm_proxy.py libs/llm/proxy.py
git commit -m "test: add failing baseline for llm cli proxy"
```

### Task 2: 实现 `CLIProxyClient.complete` 最小可用逻辑

**Files:**
- Modify: `libs/llm/proxy.py`
- Test: `tests/unit/test_llm_proxy.py`

**Step 1: Write the failing test（补充错误分支）**

```python
def test_cli_proxy_complete_raises_when_cli_fails(monkeypatch):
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
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/unit/test_llm_proxy.py -v`
Expected: FAIL，成功分支/失败分支至少一个不满足

**Step 3: Write minimal implementation**

```python
from __future__ import annotations

import json
import subprocess

from libs.llm.schemas import LLMRequest, LLMResponse


class CLIProxyClient:
    def __init__(self, command: list[str]):
        self.command = command

    def complete(self, req: LLMRequest) -> LLMResponse:
        payload = req.model_dump(mode="json")
        proc = subprocess.run(
            self.command,
            input=json.dumps(payload),
            text=True,
            capture_output=True,
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"CLI proxy failed: {proc.stderr.strip()}")

        data = json.loads(proc.stdout)
        return LLMResponse.model_validate(data)
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/unit/test_llm_proxy.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add libs/llm/proxy.py tests/unit/test_llm_proxy.py
git commit -m "feat: implement cli proxy llm client via subprocess"
```

### Task 3: 重写 `libs/llm/__init__.py` 导出面

**Files:**
- Modify: `libs/llm/__init__.py`
- Test: `tests/unit/test_llm_proxy.py`

**Step 1: Write the failing test**

```python
def test_llm_public_exports_are_simplified():
    import libs.llm as llm

    assert "CLIProxyClient" in llm.__all__
    assert "LLMRequest" in llm.__all__
    assert "LLMResponse" in llm.__all__
    assert "estimate_tokens" in llm.__all__
    assert "BudgetManager" not in llm.__all__
    assert "RateLimiter" not in llm.__all__
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/unit/test_llm_proxy.py::test_llm_public_exports_are_simplified -v`
Expected: FAIL，`__all__` 仍包含旧导出

**Step 3: Write minimal implementation**

```python
from libs.llm.proxy import CLIProxyClient
from libs.llm.schemas import LLMRequest, LLMResponse
from libs.llm.token_estimator import estimate_tokens

__all__ = [
    "CLIProxyClient",
    "LLMRequest",
    "LLMResponse",
    "estimate_tokens",
]
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/unit/test_llm_proxy.py::test_llm_public_exports_are_simplified -v`
Expected: PASS

**Step 5: Commit**

```bash
git add libs/llm/__init__.py tests/unit/test_llm_proxy.py
git commit -m "refactor: simplify llm package exports to proxy and schemas"
```

### Task 4: 删除 6 个旧 LLM 模块文件

**Files:**
- Delete: `libs/llm/router.py`
- Delete: `libs/llm/budget.py`
- Delete: `libs/llm/rate_limit.py`
- Delete: `libs/llm/registry.py`
- Delete: `libs/llm/ledger.py`
- Delete: `libs/llm/stubs.py`
- Test: `tests/unit/test_llm_proxy.py`

**Step 1: Write the failing test（锁定删除目标）**

```python
def test_removed_llm_modules_are_not_importable():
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
            assert False, f"{name} should be removed"
        except ModuleNotFoundError:
            pass
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/unit/test_llm_proxy.py::test_removed_llm_modules_are_not_importable -v`
Expected: FAIL，旧模块当前可导入

**Step 3: Write minimal implementation**

- 直接删除 6 个旧模块文件
- 不引入兼容层（按简化目标直接收敛）

**Step 4: Run test to verify it passes**

Run: `pytest tests/unit/test_llm_proxy.py::test_removed_llm_modules_are_not_importable -v`
Expected: PASS

**Step 5: Commit**

```bash
git add -A libs/llm
git commit -m "chore: remove legacy llm routing and budget modules"
```

### Task 5: 删除 2 个 LLM 路由配置文件

**Files:**
- Delete: `configs/llm_providers.yaml`
- Delete: `configs/model_routing.yaml`
- Test: `tests/unit/test_llm_proxy.py`

**Step 1: Write the failing test（文件存在性）**

```python
from pathlib import Path


def test_legacy_llm_config_files_removed():
    assert not Path("configs/llm_providers.yaml").exists()
    assert not Path("configs/model_routing.yaml").exists()
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/unit/test_llm_proxy.py::test_legacy_llm_config_files_removed -v`
Expected: FAIL，文件当前仍存在

**Step 3: Write minimal implementation**

- 删除两个配置文件
- 不新增替代配置（简化目标）

**Step 4: Run test to verify it passes**

Run: `pytest tests/unit/test_llm_proxy.py::test_legacy_llm_config_files_removed -v`
Expected: PASS

**Step 5: Commit**

```bash
git add -A configs
git commit -m "chore: remove unused llm provider routing configs"
```

### Task 6: 清理 `libs/db/repo.py` 中 LLM usage 仓储方法

**Files:**
- Modify: `libs/db/repo.py`
- Test: `tests/unit/test_llm_proxy.py`

**Step 1: Write the failing test（静态检查源码）**

```python
from pathlib import Path


def test_repo_no_llm_usage_functions():
    content = Path("libs/db/repo.py").read_text(encoding="utf-8")
    assert "def insert_llm_usage(" not in content
    assert "def aggregate_llm_spend(" not in content
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/unit/test_llm_proxy.py::test_repo_no_llm_usage_functions -v`
Expected: FAIL，源码中仍有函数定义

**Step 3: Write minimal implementation**

- 从 `libs/db/repo.py` 删除：
  - `insert_llm_usage(...)`
  - `aggregate_llm_spend(...)`
- 不改动任何表结构、迁移、SQL DDL（`llm_usage` 表保留）

**Step 4: Run test to verify it passes**

Run: `pytest tests/unit/test_llm_proxy.py::test_repo_no_llm_usage_functions -v`
Expected: PASS

**Step 5: Commit**

```bash
git add libs/db/repo.py tests/unit/test_llm_proxy.py
git commit -m "refactor: remove llm usage write and aggregation repo methods"
```

### Task 7: 清理 `libs/db/__init__.py` 导出

**Files:**
- Modify: `libs/db/__init__.py`
- Test: `tests/unit/test_llm_proxy.py`

**Step 1: Write the failing test**

```python
def test_db_init_no_llm_usage_exports():
    content = __import__("pathlib").Path("libs/db/__init__.py").read_text(encoding="utf-8")
    assert "insert_llm_usage" not in content
    assert "aggregate_llm_spend" not in content
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/unit/test_llm_proxy.py::test_db_init_no_llm_usage_exports -v`
Expected: FAIL，当前仍有导出

**Step 3: Write minimal implementation**

- 从 `libs/db/__init__.py` 的 import 列表与 `__all__` 删除：
  - `insert_llm_usage`
  - `aggregate_llm_spend`

**Step 4: Run test to verify it passes**

Run: `pytest tests/unit/test_llm_proxy.py::test_db_init_no_llm_usage_exports -v`
Expected: PASS

**Step 5: Commit**

```bash
git add libs/db/__init__.py tests/unit/test_llm_proxy.py
git commit -m "refactor: drop llm usage exports from db package"
```

### Task 8: 删除 2 个过时测试并稳定新测试文件

**Files:**
- Delete: `tests/unit/test_router_selection.py`
- Delete: `tests/unit/test_budget_manager.py`
- Modify: `tests/unit/test_llm_proxy.py`

**Step 1: Write the failing test（确保旧测试已删除）**

```python
from pathlib import Path


def test_legacy_llm_unit_tests_removed():
    assert not Path("tests/unit/test_router_selection.py").exists()
    assert not Path("tests/unit/test_budget_manager.py").exists()
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/unit/test_llm_proxy.py::test_legacy_llm_unit_tests_removed -v`
Expected: FAIL，旧测试文件当前存在

**Step 3: Write minimal implementation**

- 删除 `tests/unit/test_router_selection.py`
- 删除 `tests/unit/test_budget_manager.py`
- 保留并整理 `tests/unit/test_llm_proxy.py`，确保覆盖：
  - `CLIProxyClient.complete` 成功/失败路径
  - `libs.llm` 导出面
  - 删除目标文件/配置/旧测试存在性检查
  - DB repo / db init 清理检查

**Step 4: Run test to verify it passes**

Run: `pytest tests/unit/test_llm_proxy.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add -A tests/unit
git commit -m "test: replace legacy llm tests with proxy-focused coverage"
```

### Task 9: 单元测试全量回归与交付验收

**Files:**
- Verify only: `tests/unit/`（不新增代码）

**Step 1: Write/confirm final acceptance checklist**

```text
[ ] pytest tests/unit/ 通过
[ ] from libs.llm import CLIProxyClient 可导入
[ ] LLMRequest/LLMResponse schema 未改结构
[ ] 未删除 llm_usage 表（无 SQL migration 变更）
```

**Step 2: Run test to verify full suite**

Run: `pytest tests/unit/ -v`
Expected: PASS（允许与本任务无关的既有已知失败需单独记录）

**Step 3: Validate import and public API**

Run: `python -c "from libs.llm import CLIProxyClient, LLMRequest, LLMResponse, estimate_tokens; print('ok')"`
Expected: 输出 `ok`

**Step 4: Record evidence summary**

- 在 PR 描述或变更记录中附上：
  - `pytest tests/unit/` 关键输出摘要
  - 删除文件清单
  - “未执行任何 llm_usage DDL 变更”的确认语句

**Step 5: Commit（收尾）**

```bash
git add -A
git commit -m "chore: complete llm simplification workflow with passing unit tests"
```

---

## 风险与回滚

- 风险 1：仓库内其他模块仍 import 已删除的 LLM 文件，导致运行时报错。
  - 缓解：在 Task 9 前执行 `rg "libs\.llm\.(router|budget|rate_limit|registry|ledger|stubs)"` 并清理引用。
- 风险 2：对 `libs/db/repo.py` 方法删除后，隐式调用方崩溃。
  - 缓解：同样用 `rg "insert_llm_usage|aggregate_llm_spend"` 全仓扫描。
- 回滚策略：若影响超预期，优先回滚最近任务 commit（按 Task 粒度逐个回退），不要回滚数据库结构。

## 验收命令（最终）

- `pytest tests/unit/ -v`
- `python -c "from libs.llm import CLIProxyClient; print('ok')"`
- `rg "insert_llm_usage|aggregate_llm_spend" libs/db`
- `rg "libs\.llm\.(router|budget|rate_limit|registry|ledger|stubs)"`
