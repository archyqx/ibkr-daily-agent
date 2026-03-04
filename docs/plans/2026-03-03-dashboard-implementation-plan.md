# Streamlit Dashboard 服务 Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 在 `services/dashboard/` 下落地可运行的 Streamlit 多页面 Dashboard，覆盖账户配置、持仓分析、定期分析、系统设置，并具备 API 优先+本地回退能力。

**Architecture:** 采用 Streamlit 原生多页面结构，以 `app.py` 作为入口，`pages/` 承载业务页面，`components/` 承载 UI 复用函数，`utils/` 提供 API/配置抽象。数据流遵循“后端 API 优先、失败后本地回退/模拟数据”，确保本地演示与联调都可用。

**Tech Stack:** Python 3.11, Streamlit, Plotly, Pandas, Requests, PyYAML, streamlit-aggrid

---

### Task 1: 建立目录骨架与运行入口

**Files:**
- Create: `services/dashboard/__init__.py`
- Create: `services/dashboard/app.py`
- Create: `services/dashboard/pages/1_账户配置.py`
- Create: `services/dashboard/pages/2_持仓分析.py`
- Create: `services/dashboard/pages/3_定期分析.py`
- Create: `services/dashboard/pages/4_系统设置.py`
- Create: `services/dashboard/components/__init__.py`
- Create: `services/dashboard/utils/__init__.py`

**Step 1: 写入口最小失败验证（结构检查）**

```python
from pathlib import Path

def test_dashboard_structure_exists():
    assert Path("services/dashboard/app.py").exists()
```

**Step 2: 运行结构测试确认失败**

Run: `pytest tests/unit/test_dashboard_structure.py::test_dashboard_structure_exists -v`
Expected: FAIL（文件尚不存在）

**Step 3: 创建最小实现**

```python
# services/dashboard/app.py
import streamlit as st

st.set_page_config(page_title="IBKR Daily Agent", page_icon="📈", layout="wide")
st.title("📈 IBKR Daily Agent Dashboard")
st.markdown("账户分析 · 持仓监控 · 自动化交易")
```

**Step 4: 再次运行测试确认通过**

Run: `pytest tests/unit/test_dashboard_structure.py::test_dashboard_structure_exists -v`
Expected: PASS

**Step 5: Commit**

```bash
git add services/dashboard tests/unit/test_dashboard_structure.py
git commit -m "feat: scaffold streamlit dashboard multi-page structure"
```

### Task 2: 实现 API 与配置工具层

**Files:**
- Create: `services/dashboard/utils/api.py`
- Create: `services/dashboard/utils/config.py`
- Test: `tests/unit/test_dashboard_utils.py`

**Step 1: 写失败测试（API URL、回退读写）**

```python
def test_api_base_default(monkeypatch):
    from services.dashboard.utils.api import get_api_base
    assert get_api_base().startswith("http")
```

**Step 2: 运行测试确认失败**

Run: `pytest tests/unit/test_dashboard_utils.py -v`
Expected: FAIL（模块/函数未定义）

**Step 3: 写最小实现**

```python
def get_api_base() -> str:
    ...

def load_account_config() -> dict:
    ...

def save_account_config(config: dict) -> dict:
    ...
```

**Step 4: 运行测试确认通过**

Run: `pytest tests/unit/test_dashboard_utils.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add services/dashboard/utils tests/unit/test_dashboard_utils.py
git commit -m "feat: add dashboard api and config utilities"
```

### Task 3: 实现图表组件

**Files:**
- Create: `services/dashboard/components/charts.py`
- Test: `tests/unit/test_dashboard_charts.py`

**Step 1: 写失败测试（返回 Plotly Figure）**

```python
def test_create_line_chart_returns_figure():
    fig = create_line_chart(["2026-01-01"], [100], "净值")
    assert fig.to_dict()["data"]
```

**Step 2: 运行测试确认失败**

Run: `pytest tests/unit/test_dashboard_charts.py -v`
Expected: FAIL

**Step 3: 写最小实现**

```python
def create_candlestick_chart(df):
    ...

def create_pie_chart(data, labels):
    ...

def create_line_chart(x, y, title):
    ...
```

**Step 4: 运行测试确认通过**

Run: `pytest tests/unit/test_dashboard_charts.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add services/dashboard/components/charts.py tests/unit/test_dashboard_charts.py
git commit -m "feat: add reusable plotly chart components for dashboard"
```

### Task 4: 实现认证与表单组件

**Files:**
- Create: `services/dashboard/components/auth.py`
- Create: `services/dashboard/components/forms.py`
- Test: `tests/unit/test_dashboard_components.py`

**Step 1: 写失败测试（OAuth URL 与表单 schema）**

```python
def test_github_oauth_url_contains_scope():
    from services.dashboard.components.auth import build_github_auth_url
    assert "scope=repo" in build_github_auth_url("abc")
```

**Step 2: 运行测试确认失败**

Run: `pytest tests/unit/test_dashboard_components.py -v`
Expected: FAIL

**Step 3: 写最小实现**

```python
def build_github_auth_url(client_id: str) -> str:
    ...

def github_oauth_button() -> bool:
    ...
```

**Step 4: 运行测试确认通过**

Run: `pytest tests/unit/test_dashboard_components.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add services/dashboard/components tests/unit/test_dashboard_components.py
git commit -m "feat: add dashboard auth and form components"
```

### Task 5: 完成四个页面业务逻辑

**Files:**
- Modify: `services/dashboard/pages/1_账户配置.py`
- Modify: `services/dashboard/pages/2_持仓分析.py`
- Modify: `services/dashboard/pages/3_定期分析.py`
- Modify: `services/dashboard/pages/4_系统设置.py`

**Step 1: 写页面级快照测试（至少校验页面函数可导入）**

```python
def test_pages_importable():
    import services.dashboard.pages  # noqa: F401
```

**Step 2: 运行测试确认失败**

Run: `pytest tests/unit/test_dashboard_pages.py -v`
Expected: FAIL

**Step 3: 完成页面实现**

```python
# 页面包含：查询、表格、图表、保存、错误提示、中文文案
```

**Step 4: 运行测试确认通过**

Run: `pytest tests/unit/test_dashboard_pages.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add services/dashboard/pages tests/unit/test_dashboard_pages.py
git commit -m "feat: implement dashboard account, position, schedule and settings pages"
```

### Task 6: 依赖、容器化与验收

**Files:**
- Create: `services/dashboard/requirements.txt`
- Create: `services/dashboard/Dockerfile`
- Modify: `docs/README.md`（添加 dashboard 运行指引）

**Step 1: 写失败验证（依赖与镜像构建命令）**

Run: `python -m compileall services/dashboard`
Expected: 通过；若失败则修复语法错误

**Step 2: 增加依赖与 Dockerfile 最小实现**

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.port=8501"]
```

**Step 3: 运行验收命令**

Run: `python -m compileall services/dashboard && pytest tests/unit/test_dashboard_* -v`
Expected: 全部 PASS

**Step 4: 运行 LSP diagnostics**

检查新增/修改 Python 文件 diagnostics 为 0 error。

**Step 5: Commit**

```bash
git add services/dashboard docs/README.md tests/unit/test_dashboard_*
git commit -m "feat: deliver full streamlit dashboard service with docker support"
```
