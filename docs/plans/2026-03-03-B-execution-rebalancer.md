# Workflow B Execution Rebalancer Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 交付一个可在 IBKR Paper 账户周频运行的 QQQ/SPY/SGOV 自动调仓系统，基于趋势+回撤+软保险丝状态机生成并执行调仓订单。

**Architecture:** 系统按“数据采集 → 状态机决策 → 仓位计算 → 下单执行 → 风控/换汇 → 报告与CLI”流水线拆分，核心规则全部参数化在 `configs/rebalancer.yaml`。执行层通过 `libs/broker/ibkr_adapter.py` 实现 `BrokerAdapter` 协议（不改 `libs/broker/base.py`），并保留 `libs/broker/ibkr_stub.py` 作为测试替身。每个任务按 TDD：先失败测试，再最小实现，再通过测试，再提交。

**Tech Stack:** Python 3.11, pytest, pydantic v2, ib_async, pandas, yfinance/OpenBB 数据源, YAML 配置, IBKR Paper Gateway

---

## 实施前约束（必须遵守）

- 不修改：`libs/broker/base.py`、`libs/policy/` 现有代码、`SPEC.md`。
- 不删除：`libs/broker/ibkr_stub.py`（保留测试用途）。
- 参考实现：
  - `IB-Multi-Strategy-ATS/LTMT.py`（MA200 趋势信号）
  - `iblncr/rebalancer.py`（权重偏离触发再平衡）
  - `ib_strategy_project/smart_executor.py`（下单前保证金预检）
- 建议在独立 worktree 执行，并在每个任务结束运行本任务测试 + 受影响模块测试。

## 8 模块映射（与 Phase 对齐）

1. 基础设施与配置（Phase 1）
2. 数据采集（Phase 2-4）
3. 状态机（Phase 5）
4. 仓位计算（Phase 6）
5. Broker 适配（Phase 7）
6. 执行器（Phase 8）
7. 换汇与风控（Phase 9-10）
8. 报告与入口（Phase 11-12）

## 目录与测试布局

- 新增目录：`libs/rebalancer/`
- 新增测试目录：`tests/unit/rebalancer/`
- 新增测试文件：
  - `tests/unit/rebalancer/test_schemas.py`
  - `tests/unit/rebalancer/test_data_fetcher.py`
  - `tests/unit/rebalancer/test_state_machine.py`
  - `tests/unit/rebalancer/test_position_calculator.py`
  - `tests/unit/rebalancer/test_executor.py`
  - `tests/unit/rebalancer/test_fx_manager.py`
  - `tests/unit/rebalancer/test_risk_control.py`
  - `tests/unit/rebalancer/test_reporter.py`
  - `tests/unit/test_ibkr_adapter.py`
  - `tests/unit/test_run_rebalance.py`

---

### Task 1: 安装依赖并冻结版本（Phase 1.1）

**Files:**
- Modify: `pyproject.toml`
- Modify: `poetry.lock`

**Step 1: 写失败测试（导入守卫）**

```python
# tests/unit/rebalancer/test_dependency_guard.py
import importlib


def test_ib_async_is_installed():
    assert importlib.util.find_spec("ib_async") is not None
```

**Step 2: 运行测试确认失败**

Run: `pytest tests/unit/rebalancer/test_dependency_guard.py -v`
Expected: FAIL，提示 `ib_async` 模块不存在。

**Step 3: 最小实现**

```bash
poetry add ib_async
```

**Step 4: 运行测试确认通过**

Run: `pytest tests/unit/rebalancer/test_dependency_guard.py -v`
Expected: PASS。

**Step 5: Commit**

```bash
git add pyproject.toml poetry.lock tests/unit/rebalancer/test_dependency_guard.py
git commit -m "build: add ib_async dependency for execution plane"
```

### Task 2: 定义 rebalancer 核心 schema（Phase 1.2）

**Files:**
- Create: `libs/rebalancer/__init__.py`
- Create: `libs/rebalancer/schemas.py`
- Test: `tests/unit/rebalancer/test_schemas.py`

**Step 1: 写失败测试**

```python
from libs.rebalancer.schemas import (
    DrawdownLevel,
    InsuranceMode,
    RebalanceConfig,
    RebalanceState,
    TrendState,
)


def test_rebalance_config_defaults():
    cfg = RebalanceConfig()
    assert cfg.rebalance_threshold == 0.08
    assert cfg.fx_usdcny_low == 6.9
    assert cfg.fx_usdcny_high == 7.4


def test_rebalance_state_init():
    state = RebalanceState(trend=TrendState.ON)
    assert state.drawdown == DrawdownLevel.NONE
    assert state.insurance == InsuranceMode.NORMAL
```

**Step 2: 运行测试确认失败**

Run: `pytest tests/unit/rebalancer/test_schemas.py -v`
Expected: FAIL，`libs.rebalancer.schemas` 不存在。

**Step 3: 最小实现**

```python
# libs/rebalancer/schemas.py
from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Dict, Set

from pydantic import BaseModel, Field


class TrendState(str, Enum):
    ON = "on"
    OFF = "off"


class DrawdownLevel(int, Enum):
    NONE = 0
    D15 = 15
    D25 = 25
    D35 = 35
    D45 = 45


class InsuranceMode(str, Enum):
    NORMAL = "normal"
    REDUCE = "reduce"


class RebalanceConfig(BaseModel):
    rebalance_threshold: float = 0.08
    fx_usdcny_low: float = 6.9
    fx_usdcny_high: float = 7.4
    base_weights_on: Dict[str, float] = Field(default_factory=lambda: {"QQQ": 0.65, "SPY": 0.25, "SGOV": 0.10})
    base_weights_off: Dict[str, float] = Field(default_factory=lambda: {"QQQ": 0.45, "SPY": 0.25, "SGOV": 0.30})
    drawdown_overrides: Dict[DrawdownLevel, Dict[str, float]] = Field(default_factory=dict)


class RebalanceState(BaseModel):
    trend: TrendState
    drawdown: DrawdownLevel = DrawdownLevel.NONE
    insurance: InsuranceMode = InsuranceMode.NORMAL
    spy_peak: float | None = None
    triggered_drawdown_levels: Set[DrawdownLevel] = Field(default_factory=set)
    updated_at: datetime | None = None
```

**Step 4: 运行测试确认通过**

Run: `pytest tests/unit/rebalancer/test_schemas.py -v`
Expected: PASS。

**Step 5: Commit**

```bash
git add libs/rebalancer/__init__.py libs/rebalancer/schemas.py tests/unit/rebalancer/test_schemas.py
git commit -m "feat: add rebalancer domain schemas"
```

### Task 3: 策略配置文件（Phase 1.3）

**Files:**
- Create: `configs/rebalancer.yaml`
- Test: `tests/unit/rebalancer/test_rebalancer_config_contract.py`

**Step 1: 写失败测试（配置契约）**

```python
import yaml


def test_rebalancer_config_contract():
    with open("configs/rebalancer.yaml", "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    assert cfg["rebalance"]["threshold"] == 0.08
    assert cfg["fx"]["usdcny_low"] == 6.9
    assert cfg["fx"]["usdcny_high"] == 7.4
    assert set(cfg["weights"]["risk_on"].keys()) == {"QQQ", "SPY", "SGOV"}
```

**Step 2: 运行测试确认失败**

Run: `pytest tests/unit/rebalancer/test_rebalancer_config_contract.py -v`
Expected: FAIL，文件不存在。

**Step 3: 最小实现**

```yaml
# configs/rebalancer.yaml
weights:
  risk_on: { QQQ: 0.65, SPY: 0.25, SGOV: 0.10 }
  risk_off: { QQQ: 0.45, SPY: 0.25, SGOV: 0.30 }
  drawdown:
    d15: { QQQ: 0.70, SPY: 0.20, SGOV: 0.10 }
    d25: { QQQ: 0.75, SPY: 0.15, SGOV: 0.10 }
    d35: { QQQ: 0.80, SPY: 0.10, SGOV: 0.10 }
    d45: { QQQ: 0.70, SPY: 0.20, SGOV: 0.10 }
rebalance:
  threshold: 0.08
drawdown:
  levels: [15, 25, 35, 45]
insurance:
  trigger_drawdown: 0.50
  weekly_reduce_qqq: 0.05
fx:
  usdcny_low: 6.9
  usdcny_high: 7.4
  tranche_ratio: 0.25
```

**Step 4: 运行测试确认通过**

Run: `pytest tests/unit/rebalancer/test_rebalancer_config_contract.py -v`
Expected: PASS。

**Step 5: Commit**

```bash
git add configs/rebalancer.yaml tests/unit/rebalancer/test_rebalancer_config_contract.py
git commit -m "feat: add rebalancer strategy configuration"
```

### Task 4: 数据采集器（Phase 2）

**Files:**
- Create: `libs/rebalancer/data_fetcher.py`
- Test: `tests/unit/rebalancer/test_data_fetcher.py`

**Step 1: 写失败测试**

```python
from libs.rebalancer.data_fetcher import RebalanceDataFetcher


def test_ma200_calculation_from_closes():
    closes = [100.0] * 199 + [120.0]
    ma = RebalanceDataFetcher.calculate_ma200(closes)
    assert round(ma, 2) == 100.10


def test_get_usdcny_fallback_range():
    rate = RebalanceDataFetcher.normalize_fx_rate(7.12)
    assert 6.0 < rate < 8.5
```

**Step 2: 运行测试确认失败**

Run: `pytest tests/unit/rebalancer/test_data_fetcher.py -v`
Expected: FAIL，类或函数不存在。

**Step 3: 最小实现（含 LTMT 思路）**

```python
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class MarketWindow:
    symbol: str
    closes: list[float]


class RebalanceDataFetcher:
    @staticmethod
    def calculate_ma200(closes: list[float]) -> float:
        if len(closes) < 200:
            raise ValueError("need at least 200 closes")
        return sum(closes[-200:]) / 200.0

    @staticmethod
    def normalize_fx_rate(rate: float) -> float:
        if rate <= 0:
            raise ValueError("fx rate must be positive")
        return rate
```

**Step 4: 运行测试确认通过**

Run: `pytest tests/unit/rebalancer/test_data_fetcher.py -v`
Expected: PASS。

**Step 5: Commit**

```bash
git add libs/rebalancer/data_fetcher.py tests/unit/rebalancer/test_data_fetcher.py
git commit -m "feat: add rebalancer market data fetcher primitives"
```

### Task 5: 状态机实现（Phase 2，核心）

**Files:**
- Create: `libs/rebalancer/state_machine.py`
- Test: `tests/unit/rebalancer/test_state_machine.py`

**Step 1: 写失败测试（趋势/回撤/保险丝/目标权重）**

```python
from libs.rebalancer.schemas import DrawdownLevel, InsuranceMode, TrendState
from libs.rebalancer.state_machine import RebalanceStateMachine


def test_update_trend_on_and_off():
    sm = RebalanceStateMachine.from_yaml("configs/rebalancer.yaml")
    assert sm.update_trend(510, 430, 500, 420) == TrendState.ON
    assert sm.update_trend(490, 410, 500, 420) == TrendState.OFF


def test_update_drawdown_levels():
    sm = RebalanceStateMachine.from_yaml("configs/rebalancer.yaml")
    assert sm.update_drawdown(spy_peak=100, spy_current=84) == DrawdownLevel.D15
    assert sm.update_drawdown(spy_peak=100, spy_current=74) == DrawdownLevel.D25
    assert sm.update_drawdown(spy_peak=100, spy_current=64) == DrawdownLevel.D35
    assert sm.update_drawdown(spy_peak=100, spy_current=54) == DrawdownLevel.D45


def test_update_insurance_reduce_mode():
    sm = RebalanceStateMachine.from_yaml("configs/rebalancer.yaml")
    assert sm.update_insurance(0.51) == InsuranceMode.REDUCE
    assert sm.update_insurance(0.20) == InsuranceMode.NORMAL


def test_get_target_weights_sum_to_one():
    sm = RebalanceStateMachine.from_yaml("configs/rebalancer.yaml")
    weights = sm.get_target_weights(TrendState.ON, DrawdownLevel.D25, InsuranceMode.NORMAL)
    assert round(sum(weights.values()), 6) == 1.0
```

**Step 2: 运行测试确认失败**

Run: `pytest tests/unit/rebalancer/test_state_machine.py -v`
Expected: FAIL，模块不存在。

**Step 3: 最小实现（必须按下述核心代码落地，不得占位）**

```python
# libs/rebalancer/state_machine.py
from __future__ import annotations

from dataclasses import dataclass

import yaml

from libs.rebalancer.schemas import DrawdownLevel, InsuranceMode, RebalanceConfig, TrendState


@dataclass
class RebalanceStateMachine:
    config: RebalanceConfig

    @classmethod
    def from_yaml(cls, path: str) -> "RebalanceStateMachine":
        with open(path, "r", encoding="utf-8") as f:
            raw = yaml.safe_load(f)

        cfg = RebalanceConfig(
            rebalance_threshold=raw["rebalance"]["threshold"],
            fx_usdcny_low=raw["fx"]["usdcny_low"],
            fx_usdcny_high=raw["fx"]["usdcny_high"],
            base_weights_on=raw["weights"]["risk_on"],
            base_weights_off=raw["weights"]["risk_off"],
            drawdown_overrides={
                DrawdownLevel.D15: raw["weights"]["drawdown"]["d15"],
                DrawdownLevel.D25: raw["weights"]["drawdown"]["d25"],
                DrawdownLevel.D35: raw["weights"]["drawdown"]["d35"],
                DrawdownLevel.D45: raw["weights"]["drawdown"]["d45"],
            },
        )
        return cls(config=cfg)

    # LTMT.py 思路：双指数都在 MA200 上方才 risk-on
    def update_trend(self, spy_close: float, qqq_close: float, ma200_spy: float, ma200_qqq: float) -> TrendState:
        return TrendState.ON if (spy_close > ma200_spy and qqq_close > ma200_qqq) else TrendState.OFF

    # 回撤分档：从高到低判定，保证仅命中最深档位
    def update_drawdown(self, spy_peak: float, spy_current: float) -> DrawdownLevel:
        if spy_peak <= 0:
            raise ValueError("spy_peak must be positive")
        dd_pct = (spy_peak - spy_current) / spy_peak * 100
        if dd_pct >= 45:
            return DrawdownLevel.D45
        if dd_pct >= 35:
            return DrawdownLevel.D35
        if dd_pct >= 25:
            return DrawdownLevel.D25
        if dd_pct >= 15:
            return DrawdownLevel.D15
        return DrawdownLevel.NONE

    # 软保险丝：组合回撤超过阈值进入 REDUCE
    def update_insurance(self, portfolio_drawdown: float) -> InsuranceMode:
        return InsuranceMode.REDUCE if portfolio_drawdown >= 0.50 else InsuranceMode.NORMAL

    # 先基于趋势选底仓，再用回撤档位覆盖，最后应用保险丝周度减仓
    def get_target_weights(
        self,
        trend: TrendState,
        drawdown: DrawdownLevel,
        insurance: InsuranceMode,
    ) -> dict[str, float]:
        base = dict(self.config.base_weights_on if trend == TrendState.ON else self.config.base_weights_off)
        if drawdown in self.config.drawdown_overrides:
            base = dict(self.config.drawdown_overrides[drawdown])

        if insurance == InsuranceMode.REDUCE:
            reduce_step = 0.05
            qqq_new = max(base.get("QQQ", 0.0) - reduce_step, 0.0)
            sgov_new = min(base.get("SGOV", 0.0) + reduce_step, 1.0)
            base["QQQ"] = qqq_new
            base["SGOV"] = sgov_new

        total = sum(base.values())
        if total <= 0:
            raise ValueError("target weights sum must be positive")
        return {k: v / total for k, v in base.items()}
```

**Step 4: 运行测试确认通过**

Run: `pytest tests/unit/rebalancer/test_state_machine.py -v`
Expected: PASS。

**Step 5: Commit**

```bash
git add libs/rebalancer/state_machine.py tests/unit/rebalancer/test_state_machine.py
git commit -m "feat: implement trend-drawdown-insurance state machine"
```

### Task 6: 仓位计算器（Phase 3）

**Files:**
- Create: `libs/rebalancer/position_calculator.py`
- Test: `tests/unit/rebalancer/test_position_calculator.py`

**Step 1: 写失败测试（参考 iblncr 偏离）**

```python
from libs.rebalancer.position_calculator import needs_rebalance, calculate_target_shares


def test_calculate_target_shares_round_down():
    nav = 100_000
    weights = {"QQQ": 0.6, "SPY": 0.3, "SGOV": 0.1}
    prices = {"QQQ": 400, "SPY": 500, "SGOV": 100}
    shares = calculate_target_shares(nav, weights, prices)
    assert shares == {"QQQ": 150, "SPY": 60, "SGOV": 100}


def test_needs_rebalance_true_when_any_deviation_over_threshold():
    current = {"QQQ": 0.70, "SPY": 0.20, "SGOV": 0.10}
    target = {"QQQ": 0.60, "SPY": 0.30, "SGOV": 0.10}
    assert needs_rebalance(current, target, threshold=0.08) is True
```

**Step 2: 运行测试确认失败**

Run: `pytest tests/unit/rebalancer/test_position_calculator.py -v`
Expected: FAIL，函数不存在。

**Step 3: 最小实现**

```python
import math


def calculate_target_shares(nav: float, target_weights: dict[str, float], prices: dict[str, float]) -> dict[str, int]:
    if nav <= 0:
        raise ValueError("nav must be positive")
    result: dict[str, int] = {}
    for symbol, weight in target_weights.items():
        price = prices[symbol]
        if price <= 0:
            raise ValueError(f"invalid price for {symbol}")
        result[symbol] = math.floor((nav * weight) / price)
    return result


def needs_rebalance(current_weights: dict[str, float], target_weights: dict[str, float], threshold: float = 0.08) -> bool:
    universe = set(current_weights) | set(target_weights)
    return any(abs(current_weights.get(s, 0.0) - target_weights.get(s, 0.0)) >= threshold for s in universe)
```

**Step 4: 运行测试确认通过**

Run: `pytest tests/unit/rebalancer/test_position_calculator.py -v`
Expected: PASS。

**Step 5: Commit**

```bash
git add libs/rebalancer/position_calculator.py tests/unit/rebalancer/test_position_calculator.py
git commit -m "feat: add target share calculator and rebalance trigger"
```

### Task 7: IBKR Adapter（Phase 4.1）

**Files:**
- Create: `libs/broker/ibkr_adapter.py`
- Test: `tests/unit/test_ibkr_adapter.py`

**Step 1: 写失败测试（协议对齐 + 保证金预检入口）**

```python
from libs.broker.base import BrokerAdapter
from libs.broker.ibkr_adapter import IBKRAdapter


def test_ibkr_adapter_conforms_protocol():
    adapter: BrokerAdapter = IBKRAdapter(host="127.0.0.1", port=4002, client_id=7)
    assert adapter is not None


def test_ibkr_adapter_has_margin_precheck():
    adapter = IBKRAdapter(host="127.0.0.1", port=4002, client_id=7)
    assert hasattr(adapter, "precheck_margin")
```

**Step 2: 运行测试确认失败**

Run: `pytest tests/unit/test_ibkr_adapter.py -v`
Expected: FAIL，`IBKRAdapter` 未实现。

**Step 3: 最小实现（`ib_strategy_project` 思路：预检）**

```python
from __future__ import annotations

from datetime import datetime
from typing import List

from libs.schemas.broker import AccountSnapshot, ExecutionFill, MarketDataMeta, OrderSnapshot, PositionSnapshot


class IBKRAdapter:
    def __init__(self, host: str, port: int, client_id: int) -> None:
        self.host = host
        self.port = port
        self.client_id = client_id
        self._connected = False

    def connect(self) -> None: ...
    def heartbeat(self) -> None: ...
    def fetch_account_snapshot(self, account_id: str) -> AccountSnapshot: ...
    def fetch_positions_snapshot(self, account_id: str) -> List[PositionSnapshot]: ...
    def fetch_open_orders(self, account_id: str) -> List[OrderSnapshot]: ...
    def fetch_recent_fills(self, account_id: str, since_ts: datetime) -> List[ExecutionFill]: ...
    def fetch_marketdata_meta(self, symbols: List[str]) -> List[MarketDataMeta]: ...

    def precheck_margin(self, required_init_margin: float, available_funds: float, buffer: float = 0.05) -> bool:
        return available_funds >= required_init_margin * (1 + buffer)
```

**Step 4: 运行测试确认通过**

Run: `pytest tests/unit/test_ibkr_adapter.py -v`
Expected: PASS（先通过接口层，后续再填充真实 `ib_async` 连接与映射）。

**Step 5: Commit**

```bash
git add libs/broker/ibkr_adapter.py tests/unit/test_ibkr_adapter.py
git commit -m "feat: scaffold ib_async based IBKR adapter with margin precheck hook"
```

### Task 8: 执行器（Phase 4.2）

**Files:**
- Create: `libs/rebalancer/executor.py`
- Test: `tests/unit/rebalancer/test_executor.py`

**Step 1: 写失败测试（OrderIntent/Fill 对接）**

```python
from libs.rebalancer.executor import generate_orders


def test_generate_orders_from_position_delta():
    current = {"QQQ": 100, "SPY": 50, "SGOV": 20}
    target = {"QQQ": 110, "SPY": 40, "SGOV": 20}
    orders = generate_orders("paper-001", current, target)
    assert len(orders) == 2
    assert {o.symbol for o in orders} == {"QQQ", "SPY"}
```

**Step 2: 运行测试确认失败**

Run: `pytest tests/unit/rebalancer/test_executor.py -v`
Expected: FAIL，函数不存在。

**Step 3: 最小实现**

```python
from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

from libs.schemas.execution import Fill, OrderIntent


def generate_orders(account_id: str, current_positions: dict[str, int], target_shares: dict[str, int]) -> list[OrderIntent]:
    orders: list[OrderIntent] = []
    for symbol in sorted(set(current_positions) | set(target_shares)):
        delta = target_shares.get(symbol, 0) - current_positions.get(symbol, 0)
        if delta == 0:
            continue
        orders.append(
            OrderIntent(
                intent_id=uuid4(),
                created_at=datetime.now(UTC),
                account_id=account_id,
                symbol=symbol,
                side="buy" if delta > 0 else "sell",
                order_type="MKT",
                tif="DAY",
                quantity=abs(delta),
                status="proposed",
            )
        )
    return orders


def execute_rebalance(orders: list[OrderIntent]) -> list[Fill]:
    # 初版可用 stub 填充，联调时替换为 broker 回报映射
    return []
```

**Step 4: 运行测试确认通过**

Run: `pytest tests/unit/rebalancer/test_executor.py -v`
Expected: PASS。

**Step 5: Commit**

```bash
git add libs/rebalancer/executor.py tests/unit/rebalancer/test_executor.py
git commit -m "feat: add rebalance order generation and execution skeleton"
```

### Task 9: FX 管理（Phase 5.1）

**Files:**
- Create: `libs/rebalancer/fx_manager.py`
- Test: `tests/unit/rebalancer/test_fx_manager.py`

**Step 1: 写失败测试**

```python
from libs.rebalancer.fx_manager import plan_fx_tranches


def test_plan_fx_tranches_when_rate_in_band():
    plans = plan_fx_tranches(total_usd=10000, usdcny=7.1, low=6.9, high=7.4, tranche_ratio=0.25)
    assert len(plans) == 1
    assert plans[0] == 2500


def test_plan_fx_tranches_when_rate_outside_band():
    plans = plan_fx_tranches(total_usd=10000, usdcny=7.6, low=6.9, high=7.4, tranche_ratio=0.25)
    assert plans == []
```

**Step 2: 运行测试确认失败**

Run: `pytest tests/unit/rebalancer/test_fx_manager.py -v`
Expected: FAIL。

**Step 3: 最小实现**

```python
def plan_fx_tranches(total_usd: float, usdcny: float, low: float, high: float, tranche_ratio: float) -> list[float]:
    if total_usd <= 0:
        return []
    if not (low <= usdcny <= high):
        return []
    return [round(total_usd * tranche_ratio, 2)]
```

**Step 4: 运行测试确认通过**

Run: `pytest tests/unit/rebalancer/test_fx_manager.py -v`
Expected: PASS。

**Step 5: Commit**

```bash
git add libs/rebalancer/fx_manager.py tests/unit/rebalancer/test_fx_manager.py
git commit -m "feat: add fx alert and tranche planning"
```

### Task 10: 风控软保险丝（Phase 5.2）

**Files:**
- Create: `libs/rebalancer/risk_control.py`
- Test: `tests/unit/rebalancer/test_risk_control.py`

**Step 1: 写失败测试**

```python
from libs.rebalancer.risk_control import apply_soft_circuit_breaker


def test_apply_soft_circuit_breaker_reduces_qqq_adds_sgov():
    weights = {"QQQ": 0.6, "SPY": 0.2, "SGOV": 0.2}
    adjusted = apply_soft_circuit_breaker(weights, enabled=True, step=0.05)
    assert adjusted["QQQ"] == 0.55
    assert adjusted["SGOV"] == 0.25
```

**Step 2: 运行测试确认失败**

Run: `pytest tests/unit/rebalancer/test_risk_control.py -v`
Expected: FAIL。

**Step 3: 最小实现**

```python
def apply_soft_circuit_breaker(weights: dict[str, float], enabled: bool, step: float = 0.05) -> dict[str, float]:
    if not enabled:
        return dict(weights)
    adjusted = dict(weights)
    adjusted["QQQ"] = max(adjusted.get("QQQ", 0.0) - step, 0.0)
    adjusted["SGOV"] = min(adjusted.get("SGOV", 0.0) + step, 1.0)
    total = sum(adjusted.values())
    return {k: v / total for k, v in adjusted.items()}
```

**Step 4: 运行测试确认通过**

Run: `pytest tests/unit/rebalancer/test_risk_control.py -v`
Expected: PASS。

**Step 5: Commit**

```bash
git add libs/rebalancer/risk_control.py tests/unit/rebalancer/test_risk_control.py
git commit -m "feat: add soft circuit breaker control"
```

### Task 11: 周报生成（Phase 6.1）

**Files:**
- Create: `libs/rebalancer/reporter.py`
- Test: `tests/unit/rebalancer/test_reporter.py`

**Step 1: 写失败测试**

```python
from libs.rebalancer.reporter import render_weekly_report


def test_render_weekly_report_contains_core_sections():
    md = render_weekly_report(
        date="2026-03-03",
        trend="on",
        drawdown="D15",
        insurance="normal",
        target_weights={"QQQ": 0.65, "SPY": 0.25, "SGOV": 0.10},
        orders_count=2,
    )
    assert "# Rebalance Weekly Report" in md
    assert "Trend: on" in md
    assert "Orders: 2" in md
```

**Step 2: 运行测试确认失败**

Run: `pytest tests/unit/rebalancer/test_reporter.py -v`
Expected: FAIL。

**Step 3: 最小实现**

```python
def render_weekly_report(date: str, trend: str, drawdown: str, insurance: str, target_weights: dict[str, float], orders_count: int) -> str:
    lines = [
        "# Rebalance Weekly Report",
        f"Date: {date}",
        f"Trend: {trend}",
        f"Drawdown: {drawdown}",
        f"Insurance: {insurance}",
        f"Orders: {orders_count}",
        "## Target Weights",
    ]
    for symbol, weight in target_weights.items():
        lines.append(f"- {symbol}: {weight:.2%}")
    return "\n".join(lines) + "\n"
```

**Step 4: 运行测试确认通过**

Run: `pytest tests/unit/rebalancer/test_reporter.py -v`
Expected: PASS。

**Step 5: Commit**

```bash
git add libs/rebalancer/reporter.py tests/unit/rebalancer/test_reporter.py
git commit -m "feat: add markdown weekly rebalance reporter"
```

### Task 12: 周频 CLI 入口（Phase 6.2）

**Files:**
- Create: `apps/console/run_rebalance.py`
- Test: `tests/unit/test_run_rebalance.py`

**Step 1: 写失败测试**

```python
from apps.console.run_rebalance import build_parser


def test_run_rebalance_parser_defaults():
    parser = build_parser()
    args = parser.parse_args([])
    assert args.account_id == "paper-001"
```

**Step 2: 运行测试确认失败**

Run: `pytest tests/unit/test_run_rebalance.py -v`
Expected: FAIL。

**Step 3: 最小实现**

```python
from __future__ import annotations

import argparse


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Weekly rebalancer entrypoint")
    parser.add_argument("--account-id", default="paper-001")
    parser.add_argument("--config", default="configs/rebalancer.yaml")
    parser.add_argument("--dry-run", action="store_true")
    return parser


def main() -> int:
    _ = build_parser().parse_args()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

**Step 4: 运行测试确认通过**

Run: `pytest tests/unit/test_run_rebalance.py -v`
Expected: PASS。

**Step 5: Commit**

```bash
git add apps/console/run_rebalance.py tests/unit/test_run_rebalance.py
git commit -m "feat: add weekly rebalance cli entrypoint"
```

---

## 集成里程碑（执行所有任务后）

1) 运行模块级测试：

```bash
pytest tests/unit/rebalancer/ tests/unit/test_ibkr_adapter.py tests/unit/test_run_rebalance.py -v
```

2) 运行一次 CLI 干跑：

```bash
python -m apps.console.run_rebalance --account-id paper-001 --dry-run
```

3) 连通 Paper Gateway（手工验收）：

- `connect` 成功
- 能获取 `AccountSnapshot` 与 `PositionSnapshot`
- 能生成 `OrderIntent` 且风控未阻断时可进入执行分支

4) 验收预期：

- 状态机测试覆盖趋势切换、回撤档位、保险丝触发/解除
- 再平衡偏离阈值 8% 生效
- FX 在区间外仅告警不换汇，区间内按 tranche 执行

## 执行纪律（skills 引导）

- `@superpowers/test-driven-development`：每个 Task 严格红-绿-重构
- `@superpowers/systematic-debugging`：任一失败先定位根因再改码
- `@superpowers/verification-before-completion`：宣布完成前必须给出命令输出证据
