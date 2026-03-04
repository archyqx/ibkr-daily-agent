# 四大工作流设计文档

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 并行推进 M1 闭环、Execution Plane 调仓系统、OpenBB 数据补强、LLM 模块简化，将项目完成度从 20% 推至约 50%。

**Architecture:** 四大工作流按 D→C/A 并行→B 顺序执行，各工作流文件触点不重叠，可部分并行。

**Tech Stack:** Python 3.11, FastAPI, Postgres, ib_async, OpenBB v4 SDK, Pydantic v2

---

## 工作流 D：LLM 模块简化（最低风险，独立）

### 目标
删除 router/budget/rate_limit/registry/ledger/stubs，保留 schemas + token_estimator，新增 CLI proxy wrapper。

### 变更清单
- 删除文件：`libs/llm/router.py`、`libs/llm/rate_limit.py`、`libs/llm/budget.py`、`libs/llm/registry.py`、`libs/llm/ledger.py`、`libs/llm/stubs.py`
- 删除配置：`configs/llm_providers.yaml`、`configs/model_routing.yaml`
- 删除测试：`tests/unit/test_router_selection.py`、`tests/unit/test_budget_manager.py`
- 新增文件：`libs/llm/proxy.py`（CLI proxy wrapper）
- 重写文件：`libs/llm/__init__.py`
- 修改文件：`libs/db/repo.py`（移除 `insert_llm_usage`、`aggregate_llm_spend`）、`libs/db/__init__.py`
- DB：`llm_usage` 表暂保留不删

### 验收标准
- `pytest tests/unit/` 全部通过（删除相关测试后）
- `from libs.llm import CLIProxyClient` 可导入
- `libs/llm/schemas.py` 中 LLMRequest/LLMResponse 保持不变

---

## 工作流 C：OpenBB 数据平面补强（独立）

### 目标
引入 OpenBB v4 SDK 作为补充数据层，获取免费行情、宏观数据和 USD/CNY 汇率。

### 变更清单
- 新增依赖：`openbb-core`、`openbb-equity`、`openbb-economy`、`openbb-currency`、`openbb-yfinance`、`openbb-fred`
- 新增文件：`libs/data_services_domain/openbb_adapter.py`
- 新增测试：`tests/unit/test_openbb_adapter.py`

### 关键接口
```python
class OpenBBAdapter:
    def get_historical_price(symbol: str, start_date: str) -> list[dict]
    def get_usd_cny_rate() -> float
    def get_fred_series(series_id: str) -> list[dict]
    def get_company_news(symbol: str) -> list[dict]
```

### 验收标准
- `OpenBBAdapter.get_historical_price("AAPL")` 返回非空列表
- `OpenBBAdapter.get_usd_cny_rate()` 返回合理汇率值（6.5-8.0 区间）

---

## 工作流 A：M1 Pre-Trade Gate 最小闭环

### 目标
`risk_engine` + `orchestrator` → `python -m apps.console.run_daily --date YYYY-MM-DD` 跑通端到端。

### 变更清单
- 修改文件：`libs/db/repo.py`（补 gate_evaluations、order_intents CRUD）
- 新增目录：`services/risk_engine/`
  - `services/risk_engine/__init__.py`
  - `services/risk_engine/engine.py`（封装 run_pretrade_gate + correlation placeholder）
- 新增文件：`apps/console/run_daily.py`（orchestrator CLI 入口）
- 新增测试：`tests/unit/test_risk_engine.py`、`tests/unit/test_run_daily.py`

### 端到端流程
```
run_daily --date 2026-03-03
  → data_services.ingest()          # 已有
  → odds_engine.compute(event_id)   # stub: 固定返回中性 odds
  → risk_engine.evaluate(odds, portfolio_snapshot)  # 新增
  → report_service.generate(facts, odds, gate_result)  # stub: 写 Markdown
  → out/2026-03-03/report.md
```

### 验收标准
- `python -m apps.console.run_daily --date 2026-03-03` 退出码 0
- `out/2026-03-03/report.md` 存在且包含 gate 结果
- 单测覆盖 risk_engine evaluate 逻辑

---

## 工作流 B：Execution Plane — 长线自动化调仓

### 目标
基于"10 年强化版"蓝图，构建状态机驱动的 QQQ/SPY/SGOV 周频调仓系统。

### 技术选型
- IBKR API 封装：**ib_async**（1388⭐，BSD，ib_insync 继任者）
- 行情数据：yfinance（通过 OpenBB 或直接）
- 技术指标：本地计算（pandas）

### 模块结构
```
libs/rebalancer/
├── __init__.py
├── schemas.py             # TrendState, DrawdownLevel, InsuranceMode, RebalanceConfig
├── state_machine.py       # 趋势 ON/OFF + 回撤 4 档 + 软保险丝
├── position_calculator.py # 目标权重 → 目标股数
├── fx_manager.py          # 汇率告警 + 分批换汇
├── data_fetcher.py        # MA200 / SPY peak / 汇率
├── executor.py            # ib_async 下单、条件单、GTC
├── risk_control.py        # 软保险丝 + 异常暂停
└── reporter.py            # 周报生成

libs/broker/ibkr_adapter.py  # 替换 stub，基于 ib_async

configs/rebalancer.yaml      # 策略参数

apps/console/run_rebalance.py # 周频 CLI 入口
```

### 状态机定义
```python
class TrendState(Enum):
    ON = "on"    # SPY > MA200 AND QQQ > MA200
    OFF = "off"

class DrawdownLevel(Enum):
    NONE = 0
    D15 = 15     # 动用 SGOV 10%
    D25 = 25     # 动用 SGOV 25%
    D35 = 35     # 动用 SGOV 40%
    D45 = 45     # 动用 SGOV 25%

class InsuranceMode(Enum):
    NORMAL = "normal"
    REDUCE = "reduce"  # 组合回撤 ≥50%，每周 QQQ -5% SGOV +5%
```

### 目标仓位矩阵
| 状态 | QQQ | SPY | SGOV |
|------|-----|-----|------|
| 风险 ON | 65% | 25% | 10% |
| 风险 OFF | 45% | 25% | 30% |

### 再平衡规则
- 偏离 ≥8% 才触发
- 回撤每档只触发一次，创新高重置

### 验收标准
- 状态机单测：覆盖趋势切换、回撤分档、保险丝触发/解除
- Paper account 可连接并读取持仓
- 模拟调仓日志生成正确

### 参考开源
- `IB-Multi-Strategy-ATS/LTMT.py` — MA200 信号
- `ib_strategy_project/smart_executor.py` — 批量执行 + 保证金预检
- `iblncr/rebalancer.py` — 目标权重偏离计算
- `market-timing/MA200` — 假信号平滑

---

## 依赖与执行顺序

```
D (LLM 简化) ─────────────────→ 独立，先做
C (OpenBB 数据) ──┐
                   ├──→ 并行推进
A (M1 闭环)   ────┘
B (调仓系统)  ─────→ 依赖 A 的 gate + C 的行情数据，最后做
```

## 关联路径

- 规格：`SPEC.md`（只读）
- 策略配置：`configs/account_dna.yaml`
- 分层路由：`AGENTS.md` 十三章
- 进度报告：`docs/2026-03-03-progress-report.md`
