# 工作流 C：OpenBB 数据平面补强（OpenBB v4 SDK）实现计划

> **子技能指引（执行阶段建议启用）**
> - 必选：`superpowers/executing-plans`（按任务逐条执行、每步可验收）
> - 必选：`superpowers/test-driven-development`（严格 RED→GREEN→REFACTOR）
> - 建议：`superpowers/verification-before-completion`（完成前跑全量验证命令）
> - 可选：`git-master`（如需要拆分原子提交）

**目标：**在不改动现有 `services/data_services` 路由代码的前提下，引入 OpenBB v4 SDK（固定 `yfinance` 免费 provider）作为补充数据层，并提供一个可单测（mock、无网络依赖）的 `OpenBBAdapter`。

**架构：**新增 `libs/data_services_domain/openbb_adapter.py` 作为 OpenBB SDK 的同步包装层；所有对外方法返回“稳定的 Python 基础结构”（`list[dict]` / `float`），单测通过 `monkeypatch` 替换模块内 `obb` 引用来隔离网络与第三方依赖。

**技术栈：**Python 3.11、pytest、FastAPI（本工作流不接入路由）、OpenBB v4 SDK（`from openbb import obb`）、provider 固定 `yfinance`。

---

## 输入依据（已确认）

- 设计文档工作流 C：`docs/plans/2026-03-03-four-workstreams-design.md`
  - 目标：引入 OpenBB v4 SDK 获取免费行情、宏观数据、USD/CNY 汇率
  - 变更：新增 OpenBB 依赖；新增 `libs/data_services_domain/openbb_adapter.py`；新增 `tests/unit/test_openbb_adapter.py`
  - 关键接口：`get_historical_price` / `get_usd_cny_rate` / `get_fred_series` / `get_company_news`
- 现状边界：`services/data_services/app/routes.py` 目前仅包含健康检查与 RSS ingest、事件/证据查询；本工作流 **不修改** 该文件。

---

## 约束与非目标

- **必须做**
  - provider 固定为 `yfinance`（免费无需 key）
  - 使用 `from openbb import obb`
  - USD/CNY 符号固定为 `USDCNY=X`
  - 单元测试 mock `obb`，测试过程不依赖网络
  - 采用 TDD：先写失败测试，再写最小实现，再跑绿

- **禁止做**
  - 不修改现有 `services/data_services` 代码（含 `services/data_services/app/routes.py`）
  - 不引入付费 provider（如 polygon、intrinio 等）
  - 不修改 `SPEC.md`

- **非目标（本计划不覆盖）**
  - 不新增 FastAPI 路由/接口（后续如需暴露 API，另起工作流）
  - 不做真实外部连通性保障（仅提供可选 smoke 命令，不进入单测）

---

## 设计决策（需要一次性定死，避免后续漂移）

1) `get_historical_price` 的 `start_date`

- 设计文档接口签名写了 `start_date: str`，但验收示例写了 `get_historical_price("AAPL")`。
- **建议决策**：实现为 `start_date: str | None = None`，当为空时给一个保守默认值（例如 `"2000-01-01"`）。
- 理由：兼容示例调用；同时保留可控起始日期。

2) 统一返回结构（稳定、可被上层消费）

- `get_historical_price(...) -> list[dict]`：每条记录至少包含 `date`（ISO 字符串）与 `close`（float）。
- `get_usd_cny_rate() -> float`：返回最近收盘/最新值（float）。
- `get_fred_series(...) -> list[dict]`：每条至少包含 `date` 与 `value`。
- `get_company_news(...) -> list[dict]`：每条至少包含 `published_at`、`title`、`url`（字段不足则留空字符串）。

3) 可测试性

- 生产代码中直接 `from openbb import obb`。
- 单测通过 `monkeypatch.setattr(libs.data_services_domain.openbb_adapter, "obb", fake_obb)` 替换。

---

## 任务拆分（bite-sized，严格 TDD）

### Task 0：确定依赖落点与测试运行方式

**目的：**避免“装了依赖但 pytest 运行环境不一致”。

**检查点：**

- 当前仅 `services/data_services/pyproject.toml` 使用 Poetry
- 根目录 `Makefile test` 是 placeholder
- 根目录 `pytest.ini` 设定 `pythonpath = .`

**建议执行方式（推荐）：**使用 data_services 的 Poetry 环境安装依赖，但用根目录的 pytest 配置运行测试。

Run（从仓库根目录）：

```bash
cd services/data_services
poetry install
poetry run pytest -c ../../pytest.ini ../../tests/unit/test_settings_load.py -q
```

Expected：PASS（用来证明“Poetry 环境 + 根 pytest.ini”可用）。

---

### Task 1：安装 OpenBB v4 相关依赖（yfinance + fred 插件）

**Files：**

- Modify: `services/data_services/pyproject.toml`

**Step 1：在 Poetry 环境添加依赖**

Run：

```bash
cd services/data_services
poetry add \
  openbb-core \
  openbb-equity \
  openbb-economy \
  openbb-currency \
  openbb-yfinance \
  openbb-fred
```

Expected：`pyproject.toml` / `poetry.lock` 更新（如存在 lock）。

**Step 2：快速验证 SDK 可导入（不触发网络）**

Run：

```bash
cd services/data_services
poetry run python -c "from openbb import obb; print(type(obb))"
```

Expected：打印出一个对象类型；命令退出码 0。

**回滚方案：**若依赖冲突或安装过重，先 `poetry remove openbb-*` 回滚到干净状态，再重新选择版本约束（例如锁定 `>=4,<5`）。

---

### Task 2：为 OpenBBAdapter 写首个失败测试（get_historical_price 返回结构）

**Files：**

- Create: `tests/unit/test_openbb_adapter.py`

**Step 1：写失败测试（RED）**

写入以下最小测试（先只覆盖 1 个方法）：

```python
# tests/unit/test_openbb_adapter.py

from libs.data_services_domain.openbb_adapter import OpenBBAdapter


def test_get_historical_price_returns_list_of_dicts(monkeypatch):
    import libs.data_services_domain.openbb_adapter as mod

    calls = {}

    class FakeEquityPrice:
        @staticmethod
        def historical(*, symbol: str, start_date: str, provider: str):
            calls["symbol"] = symbol
            calls["start_date"] = start_date
            calls["provider"] = provider
            return [
                {"date": "2026-03-01", "close": 180.0},
                {"date": "2026-03-02", "close": 181.5},
            ]

    class FakeEquity:
        price = FakeEquityPrice

    class FakeOBB:
        equity = FakeEquity

    monkeypatch.setattr(mod, "obb", FakeOBB)

    adapter = OpenBBAdapter()
    out = adapter.get_historical_price("AAPL", start_date="2026-03-01")

    assert isinstance(out, list)
    assert out and isinstance(out[0], dict)
    assert out[0]["date"] == "2026-03-01"
    assert out[0]["close"] == 180.0
    assert calls["provider"] == "yfinance"
    assert calls["symbol"] == "AAPL"
```

**Step 2：运行单测确认失败（Verify RED）**

Run：

```bash
cd services/data_services
poetry run pytest -c ../../pytest.ini ../../tests/unit/test_openbb_adapter.py::test_get_historical_price_returns_list_of_dicts -q
```

Expected：FAIL（因为 `libs.data_services_domain.openbb_adapter` 尚不存在或 `OpenBBAdapter` 未实现）。

---

### Task 3：实现最小 OpenBBAdapter（仅让首个测试变绿）

**Files：**

- Create: `libs/data_services_domain/openbb_adapter.py`

**Step 1：写最小实现（GREEN）**

先只实现让 Task 2 通过所需的最小代码：

```python
# libs/data_services_domain/openbb_adapter.py

from __future__ import annotations

from typing import Any

from openbb import obb


_YFINANCE_PROVIDER = "yfinance"


class OpenBBAdapter:
    def get_historical_price(self, symbol: str, start_date: str) -> list[dict[str, Any]]:
        # 返回值在这里保持为 Python 基础结构，避免上层绑定 OpenBB 的内部类型。
        return obb.equity.price.historical(symbol=symbol, start_date=start_date, provider=_YFINANCE_PROVIDER)
```

**Step 2：运行单测确认通过（Verify GREEN）**

Run：

```bash
cd services/data_services
poetry run pytest -c ../../pytest.ini ../../tests/unit/test_openbb_adapter.py::test_get_historical_price_returns_list_of_dicts -q
```

Expected：PASS。

**Step 3：**保持最小实现即可，下一步进入 Task 3a 通过测试驱动让 `start_date` 可选。

---

### Task 3a：让 start_date 可选（兼容 `get_historical_price("AAPL")` 示例）

**Files：**

- Modify: `tests/unit/test_openbb_adapter.py`
- Modify: `libs/data_services_domain/openbb_adapter.py`

**Step 1：新增失败测试（RED）**

在 `tests/unit/test_openbb_adapter.py` 追加：

```python


def test_get_historical_price_allows_omitting_start_date(monkeypatch):
    import libs.data_services_domain.openbb_adapter as mod

    calls = {}

    class FakeEquityPrice:
        @staticmethod
        def historical(*, symbol: str, start_date: str, provider: str):
            calls["symbol"] = symbol
            calls["start_date"] = start_date
            calls["provider"] = provider
            return [{"date": "2026-03-01", "close": 180.0}]

    class FakeEquity:
        price = FakeEquityPrice

    class FakeOBB:
        equity = FakeEquity

    monkeypatch.setattr(mod, "obb", FakeOBB)

    adapter = mod.OpenBBAdapter()
    out = adapter.get_historical_price("AAPL")

    assert out and out[0]["close"] == 180.0
    assert calls["provider"] == "yfinance"
    assert calls["symbol"] == "AAPL"
    assert calls["start_date"] == "2000-01-01"
```

Run：

```bash
cd services/data_services
poetry run pytest -c ../../pytest.ini ../../tests/unit/test_openbb_adapter.py::test_get_historical_price_allows_omitting_start_date -q
```

Expected：FAIL（实现尚未支持默认 start_date）。

**Step 2：最小实现（GREEN）**

将 `get_historical_price` 的签名改为 `start_date: str | None = None`，并在为空时使用默认值（例如 `"2000-01-01"`）：

```python
    def get_historical_price(self, symbol: str, start_date: str | None = None) -> list[dict[str, Any]]:
        start = start_date or "2000-01-01"
        return obb.equity.price.historical(symbol=symbol, start_date=start, provider=_YFINANCE_PROVIDER)
```

Run：

```bash
cd services/data_services
poetry run pytest -c ../../pytest.ini ../../tests/unit/test_openbb_adapter.py::test_get_historical_price_allows_omitting_start_date -q
```

Expected：PASS。

---

### Task 4：为 get_usd_cny_rate 写失败测试（返回 float，符号 USDCNY=X）

**Files：**

- Modify: `tests/unit/test_openbb_adapter.py`

**Step 1：新增失败测试（RED）**

追加：

```python


def test_get_usd_cny_rate_returns_float(monkeypatch):
    import libs.data_services_domain.openbb_adapter as mod

    calls = {}

    class FakeCurrencyPrice:
        @staticmethod
        def historical(*, symbol: str, provider: str):
            calls["symbol"] = symbol
            calls["provider"] = provider
            return [{"close": 7.12}]

    class FakeCurrency:
        price = FakeCurrencyPrice

    class FakeOBB:
        currency = FakeCurrency

    monkeypatch.setattr(mod, "obb", FakeOBB)

    adapter = mod.OpenBBAdapter()
    out = adapter.get_usd_cny_rate()

    assert isinstance(out, float)
    assert out == 7.12
    assert calls["provider"] == "yfinance"
    assert calls["symbol"] == "USDCNY=X"
```

**Step 2：运行确认失败（Verify RED）**

Run：

```bash
cd services/data_services
poetry run pytest -c ../../pytest.ini ../../tests/unit/test_openbb_adapter.py::test_get_usd_cny_rate_returns_float -q
```

Expected：FAIL（方法未实现）。

---

### Task 5：实现 get_usd_cny_rate（最小变绿）

**Files：**

- Modify: `libs/data_services_domain/openbb_adapter.py`

**Step 1：最小实现（GREEN）**

在类中新增：

```python
    def get_usd_cny_rate(self) -> float:
        rows = obb.currency.price.historical(symbol="USDCNY=X", provider=_YFINANCE_PROVIDER)
        if not rows:
            raise ValueError("empty USD/CNY series")
        last = rows[-1]
        return float(last["close"])
```

**Step 2：跑测试（Verify GREEN）**

Run：

```bash
cd services/data_services
poetry run pytest -c ../../pytest.ini ../../tests/unit/test_openbb_adapter.py::test_get_usd_cny_rate_returns_float -q
```

Expected：PASS。

**Step 3（REFACTOR）：**如果你在 Task 0/1 的探索中发现 OpenBB 的 currency API 路径不同（例如不是 `currency.price.historical`），先让单测 mock 与生产实现一致，再补一个“可选 smoke”验证真实路径。

---

### Task 6：为 get_fred_series 写最小失败测试（mock，无网络）

**Files：**

- Modify: `tests/unit/test_openbb_adapter.py`

**Step 1：新增失败测试（RED）**

追加：

```python


def test_get_fred_series_returns_list_of_dicts(monkeypatch):
    import libs.data_services_domain.openbb_adapter as mod

    class FakeFred:
        @staticmethod
        def series(*, series_id: str):
            return [{"date": "2026-03-01", "value": 100.0}]

    class FakeEconomy:
        fred = FakeFred

    class FakeOBB:
        economy = FakeEconomy

    monkeypatch.setattr(mod, "obb", FakeOBB)

    adapter = mod.OpenBBAdapter()
    out = adapter.get_fred_series("DGS10")

    assert isinstance(out, list)
    assert out and out[0]["date"] == "2026-03-01"
```

**Step 2：运行确认失败（Verify RED）**

Run：

```bash
cd services/data_services
poetry run pytest -c ../../pytest.ini ../../tests/unit/test_openbb_adapter.py::test_get_fred_series_returns_list_of_dicts -q
```

Expected：FAIL。

---

### Task 7：实现 get_fred_series（最小变绿）

**Files：**

- Modify: `libs/data_services_domain/openbb_adapter.py`

**Step 1：最小实现（GREEN）**

新增：

```python
    def get_fred_series(self, series_id: str) -> list[dict[str, Any]]:
        # 这里的调用路径需以 OpenBB v4 实际 API 为准；单测通过 monkeypatch 保证无网络。
        return obb.economy.fred.series(series_id=series_id)
```

**Step 2：跑测试（Verify GREEN）**

Run：

```bash
cd services/data_services
poetry run pytest -c ../../pytest.ini ../../tests/unit/test_openbb_adapter.py::test_get_fred_series_returns_list_of_dicts -q
```

Expected：PASS。

---

### Task 8：为 get_company_news 写最小失败测试（mock，无网络）

**Files：**

- Modify: `tests/unit/test_openbb_adapter.py`

**Step 1：新增失败测试（RED）**

追加：

```python


def test_get_company_news_returns_list_of_dicts(monkeypatch):
    import libs.data_services_domain.openbb_adapter as mod

    class FakeEquityNews:
        @staticmethod
        def company(*, symbol: str, provider: str):
            return [{"published_at": "2026-03-02T00:00:00Z", "title": "x", "url": "https://e.com"}]

    class FakeEquity:
        news = FakeEquityNews

    class FakeOBB:
        equity = FakeEquity

    monkeypatch.setattr(mod, "obb", FakeOBB)

    adapter = mod.OpenBBAdapter()
    out = adapter.get_company_news("AAPL")

    assert isinstance(out, list)
    assert out and out[0]["title"] == "x"
```

**Step 2：运行确认失败（Verify RED）**

Run：

```bash
cd services/data_services
poetry run pytest -c ../../pytest.ini ../../tests/unit/test_openbb_adapter.py::test_get_company_news_returns_list_of_dicts -q
```

Expected：FAIL。

---

### Task 9：实现 get_company_news（固定 yfinance provider）

**Files：**

- Modify: `libs/data_services_domain/openbb_adapter.py`

**Step 1：最小实现（GREEN）**

新增：

```python
    def get_company_news(self, symbol: str) -> list[dict[str, Any]]:
        # provider 固定 yfinance，避免引入付费新闻源。
        return obb.equity.news.company(symbol=symbol, provider=_YFINANCE_PROVIDER)
```

**Step 2：跑测试（Verify GREEN）**

Run：

```bash
cd services/data_services
poetry run pytest -c ../../pytest.ini ../../tests/unit/test_openbb_adapter.py::test_get_company_news_returns_list_of_dicts -q
```

Expected：PASS。

---

### Task 10：补一个“真实 SDK 路径确认”的可选 smoke（不进单测）

**目的：**弥补单测全部 mock 可能掩盖 OpenBB v4 API 路径差异的风险。

**注意：**此步骤会触发网络请求；不要让 CI/单测依赖它。

Run（可选）：

```bash
cd services/data_services
poetry run python - <<'PY'
from libs.data_services_domain.openbb_adapter import OpenBBAdapter

ad = OpenBBAdapter()
print('USD/CNY:', ad.get_usd_cny_rate())
print('AAPL hist sample rows:', len(ad.get_historical_price('AAPL', start_date='2026-01-01')))
PY
```

Expected：打印出 USD/CNY 数值；AAPL 历史行数为正。

---

### Task 11：全量验证

Run：

```bash
cd services/data_services
poetry run pytest -c ../../pytest.ini ../../tests/unit/test_openbb_adapter.py -q
```

Expected：PASS。

（可选）跑整个单测目录：

```bash
cd services/data_services
poetry run pytest -c ../../pytest.ini ../../tests/unit/ -q
```

---

## 最终产物清单

- 新增依赖：`openbb-core`、`openbb-equity`、`openbb-economy`、`openbb-currency`、`openbb-yfinance`、`openbb-fred`
- 新增文件：`libs/data_services_domain/openbb_adapter.py`
- 新增测试：`tests/unit/test_openbb_adapter.py`

---

## 风险与应对

- OpenBB v4 API 路径/参数可能与示例不一致：用 Task 10 smoke 及时发现；必要时以“最少改动”调整适配器的调用路径。
- 依赖体积/冲突：优先锁到 `4.x`；若冲突严重，先移除依赖回滚，再逐个添加定位冲突源。
- 单测完全 mock 可能导致“假绿”：坚持 smoke 只做人工验证，不把网络引入 pytest。
