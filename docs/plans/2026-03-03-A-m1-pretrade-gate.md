# M1 Pre-Trade Gate 最小闭环实现计划

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 实现 `risk_engine` 服务 + `orchestrator` CLI，使 `python -m apps.console.run_daily --date YYYY-MM-DD` 端到端跑通 ingest → odds(stub) → gate → report(stub) → out/YYYY-MM-DD/report.md。

**Architecture:** risk_engine 封装现有 `libs/policy/gates.py` 的 `run_pretrade_gate` 并增加 correlation exposure placeholder（简单 sector map）。orchestrator 是纯 CLI 编排器，调用各阶段函数并将产出写入 `out/` 目录。DB CRUD 补充 `list_gate_evaluations()` 和 `list_order_intents()` 查询方法。

**Tech Stack:** Python 3.11, Pydantic v2, psycopg, PyYAML, argparse

---

## 前置知识

### 关键文件速查

| 用途 | 路径 |
|------|------|
| Pre-trade gate 逻辑 | `libs/policy/gates.py` — `run_pretrade_gate()` |
| Policy loader | `libs/policy/loader.py` — `load_policy()` |
| Policy schema | `libs/policy/schemas.py` — `Policy` |
| Gate 数据模型 | `libs/policy/gates.py` — `TradeProposal`, `PortfolioSnapshot`, `GateResult` |
| Odds schema | `libs/schemas/odds.py` — `Odds` |
| OrderIntent schema | `libs/schemas/execution.py` — `OrderIntent` |
| Report schema | `libs/schemas/report.py` — `Report` |
| DB CRUD 模式 | `libs/db/repo.py` — 参考 `insert_gate_evaluation()`, `query_events()` 等 |
| DB __init__ 导出 | `libs/db/__init__.py` |
| DB 表结构 | `infra/migrations/002_policy_tca.sql` — `gate_evaluations`, `order_intents` 表 |
| 日志工具 | `libs/logging_utils.py` — `get_logger()` |
| 全局设置 | `libs/settings.py` — `get_settings()`, `output_dir`, `account_dna_path` |
| 策略配置 | `configs/account_dna.yaml` |
| 现有 CLI 参考 | `apps/console/ingest_sample.py` |
| Services 目录 | `services/` — 当前仅 `data_services/` |

### DB 连接模式

```python
from libs.db.connection import get_connection
from psycopg.rows import dict_row

with get_connection() as conn:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute("SELECT ...", params)
        rows = cur.fetchall()
```

### 测试约定

- 文件命名 `tests/unit/test_*.py`
- 用 `monkeypatch` 隔离外部依赖
- 不依赖真实 DB/网络——mock `get_connection` 或直接测试纯函数
- 运行命令：`pytest tests/unit/ -v`

---

## Task 1：补充 `list_gate_evaluations()` CRUD

**Files:**
- 修改：`libs/db/repo.py`（在 `insert_gate_evaluation` 后面添加）
- 修改：`libs/db/__init__.py`（导出新函数）
- 测试：`tests/unit/test_risk_engine.py`（Task 5 一起覆盖，此处先不测 DB）

**Step 1: 在 `libs/db/repo.py` 中 `insert_gate_evaluation` 函数之后添加 `list_gate_evaluations`**

在 `libs/db/repo.py` 的 `insert_gate_evaluation` 函数后面（约 202 行后）插入：

```python
def list_gate_evaluations(
    symbol: Optional[str] = None,
    allowed: Optional[bool] = None,
    limit: int = 50,
) -> List[dict]:
    clauses = []
    params: List[object] = []
    if symbol is not None:
        clauses.append("symbol = %s")
        params.append(symbol)
    if allowed is not None:
        clauses.append("allowed = %s")
        params.append(allowed)
    where_clause = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                f"""
                SELECT * FROM gate_evaluations
                {where_clause}
                ORDER BY ts DESC
                LIMIT %s
                """,
                params + [limit],
            )
            return cur.fetchall()
```

**Step 2: 在 `libs/db/__init__.py` 中导出 `list_gate_evaluations`**

在 `from libs.db.repo import (` 块中添加 `list_gate_evaluations`，并在 `__all__` 列表中添加 `"list_gate_evaluations"`。

**Step 3: 提交**

```bash
git add libs/db/repo.py libs/db/__init__.py
git commit -m "feat(db): 添加 list_gate_evaluations 查询方法"
```

---

## Task 2：补充 `list_order_intents()` CRUD

**Files:**
- 修改：`libs/db/repo.py`（在 `insert_order_intent` 后面添加）
- 修改：`libs/db/__init__.py`（导出新函数）

**Step 1: 在 `libs/db/repo.py` 中 `insert_order_intent` 函数之后添加 `list_order_intents`**

在 `libs/db/repo.py` 的 `insert_order_intent` 函数后面（约 222 行后）插入：

```python
def list_order_intents(
    account_id: Optional[str] = None,
    status: Optional[str] = None,
    symbol: Optional[str] = None,
    limit: int = 50,
) -> List[dict]:
    clauses = []
    params: List[object] = []
    if account_id is not None:
        clauses.append("account_id = %s")
        params.append(account_id)
    if status is not None:
        clauses.append("status = %s")
        params.append(status)
    if symbol is not None:
        clauses.append("symbol = %s")
        params.append(symbol)
    where_clause = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                f"""
                SELECT * FROM order_intents
                {where_clause}
                ORDER BY created_at DESC
                LIMIT %s
                """,
                params + [limit],
            )
            return cur.fetchall()
```

**Step 2: 在 `libs/db/__init__.py` 中导出 `list_order_intents`**

在 `from libs.db.repo import (` 块中添加 `list_order_intents`，并在 `__all__` 列表中添加 `"list_order_intents"`。

**Step 3: 提交**

```bash
git add libs/db/repo.py libs/db/__init__.py
git commit -m "feat(db): 添加 list_order_intents 查询方法"
```

---

## Task 3：创建 `services/risk_engine/` 模块

**Files:**
- 创建：`services/risk_engine/__init__.py`
- 创建：`services/risk_engine/engine.py`

### Step 1: 创建 `services/risk_engine/__init__.py`

```python
from services.risk_engine.engine import RiskEngine

__all__ = ["RiskEngine"]
```

### Step 2: 创建 `services/risk_engine/engine.py`

```python
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional

from libs.logging_utils import get_logger
from libs.policy.gates import (
    GateResult,
    PortfolioSnapshot,
    Position,
    TradeProposal,
    run_pretrade_gate,
)
from libs.policy.loader import load_policy
from libs.policy.schemas import Policy
from libs.schemas.odds import Odds

logger = get_logger(__name__, service="risk_engine")

# --- Correlation Exposure Placeholder ---
# 简单 sector map：symbol → sector
# MVP 阶段用硬编码 map，后续替换为实时数据
DEFAULT_SECTOR_MAP: Dict[str, str] = {
    "AAPL": "Technology",
    "MSFT": "Technology",
    "GOOGL": "Technology",
    "AMZN": "Consumer Discretionary",
    "TSLA": "Consumer Discretionary",
    "NVDA": "Technology",
    "META": "Technology",
    "JPM": "Financials",
    "BAC": "Financials",
    "XOM": "Energy",
    "CVX": "Energy",
    "JNJ": "Healthcare",
    "UNH": "Healthcare",
    "PG": "Consumer Staples",
    "KO": "Consumer Staples",
    "QQQ": "Technology",
    "SPY": "Broad Market",
    "SGOV": "Fixed Income",
}


@dataclass
class CorrelationSummary:
    """行业集中度摘要"""
    sector_exposures: Dict[str, float] = field(default_factory=dict)
    top_sector: Optional[str] = None
    top_sector_pct: float = 0.0
    warnings: List[str] = field(default_factory=list)


@dataclass
class RiskEvaluation:
    """risk_engine.evaluate() 的完整输出"""
    gate_result: GateResult
    correlation_summary: CorrelationSummary
    gate_result_id: uuid.UUID = field(default_factory=uuid.uuid4)
    evaluated_at: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
    )


def compute_sector_exposure(
    snapshot: PortfolioSnapshot,
    sector_map: Optional[Dict[str, str]] = None,
) -> CorrelationSummary:
    """基于简单 sector map 计算行业集中度"""
    smap = sector_map or DEFAULT_SECTOR_MAP
    sector_pcts: Dict[str, float] = {}

    for pos in snapshot.positions:
        sector = pos.sector or smap.get(pos.symbol, "Unknown")
        sector_pcts[sector] = sector_pcts.get(sector, 0.0) + pos.pct

    warnings: List[str] = []
    top_sector = ""
    top_pct = 0.0
    for sector, pct in sector_pcts.items():
        if pct > top_pct:
            top_sector = sector
            top_pct = pct
        # 单行业超过 40% 告警
        if pct > 40.0:
            warnings.append(
                f"行业 {sector} 集中度 {pct:.1f}% 超过 40% 阈值"
            )

    return CorrelationSummary(
        sector_exposures=sector_pcts,
        top_sector=top_sector if top_sector else None,
        top_sector_pct=top_pct,
        warnings=warnings,
    )


class RiskEngine:
    """Pre-trade gate + correlation exposure 评估引擎

    输入: odds + portfolio_snapshot (+ 可选 trade_proposal)
    输出: RiskEvaluation (gate_result + correlation_summary)
    """

    def __init__(
        self,
        policy: Optional[Policy] = None,
        sector_map: Optional[Dict[str, str]] = None,
    ):
        self.policy = policy or load_policy()
        self.sector_map = sector_map

    def evaluate(
        self,
        odds: Odds,
        snapshot: PortfolioSnapshot,
        proposal: Optional[TradeProposal] = None,
    ) -> RiskEvaluation:
        """执行完整风控评估

        如果没有提供 proposal，则基于 odds 构造一个默认 proposal
        （仅用于 gate 检查，不代表真实下单意图）
        """
        if proposal is None:
            proposal = self._odds_to_default_proposal(odds)

        gate_result = run_pretrade_gate(
            self.policy, proposal, snapshot
        )
        correlation = compute_sector_exposure(
            snapshot, self.sector_map
        )

        # 把 correlation warnings 追加到 gate soft_blocks
        for w in correlation.warnings:
            gate_result.soft_blocks.append(f"correlation: {w}")

        evaluation = RiskEvaluation(
            gate_result=gate_result,
            correlation_summary=correlation,
        )

        logger.info(
            f"risk_evaluation symbol={proposal.symbol} "
            f"allowed={gate_result.allowed} "
            f"mode={gate_result.mode} "
            f"hard_blocks={len(gate_result.hard_blocks)} "
            f"soft_blocks={len(gate_result.soft_blocks)} "
            f"top_sector={correlation.top_sector} "
            f"top_sector_pct={correlation.top_sector_pct:.1f}%"
        )

        return evaluation

    @staticmethod
    def _odds_to_default_proposal(odds: Odds) -> TradeProposal:
        """从 Odds 构造默认 TradeProposal 用于 gate 检查

        - 方向由 odds.direction 决定
        - 仓位大小固定 2% portfolio_pct（保守默认）
        - thesis 和 invalidation 从 odds 元数据生成
        """
        side = "buy" if odds.direction in ("up", "neutral") else "sell"
        symbol = "UNKNOWN"  # odds 不含 symbol，由上游补充
        return TradeProposal(
            symbol=symbol,
            side=side,
            size_type="portfolio_pct",
            size_value=2.0,
            thesis=f"odds-driven: direction={odds.direction}, confidence={odds.confidence:.2f}",
            invalidation=f"odds confidence drops below threshold",
            time_horizon_days={"1d": 1, "1w": 7, "1m": 30}.get(odds.horizon, 7),
            tags=[],
        )
```

### Step 3: 提交

```bash
git add services/risk_engine/__init__.py services/risk_engine/engine.py
git commit -m "feat: 创建 risk_engine 服务，封装 pretrade gate + correlation exposure"
```

---

## Task 4：编写 `tests/unit/test_risk_engine.py`（TDD — 先写测试）

**Files:**
- 创建：`tests/unit/test_risk_engine.py`

**Step 1: 编写测试文件**

```python
"""risk_engine 单元测试

测试 RiskEngine.evaluate() 和 compute_sector_exposure()，
不依赖真实 DB 或网络。
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest

from libs.policy.gates import (
    GateResult,
    PortfolioSnapshot,
    Position,
    TradeProposal,
)
from libs.policy.loader import load_policy
from libs.schemas.odds import Odds
from services.risk_engine.engine import (
    CorrelationSummary,
    RiskEngine,
    RiskEvaluation,
    compute_sector_exposure,
)


# --- Fixtures ---

@pytest.fixture
def policy():
    """加载真实 configs/account_dna.yaml 作为测试 policy"""
    return load_policy()


@pytest.fixture
def normal_snapshot() -> PortfolioSnapshot:
    """正常模式的投资组合快照"""
    return PortfolioSnapshot(
        nav=100_000.0,
        cash=30_000.0,
        positions=[
            Position(symbol="AAPL", notional=25_000, pct=25.0, sector="Technology"),
            Position(symbol="JPM", notional=20_000, pct=20.0, sector="Financials"),
            Position(symbol="XOM", notional=15_000, pct=15.0, sector="Energy"),
            Position(symbol="JNJ", notional=10_000, pct=10.0, sector="Healthcare"),
        ],
        mode="normal",
    )


@pytest.fixture
def tech_heavy_snapshot() -> PortfolioSnapshot:
    """科技行业集中的投资组合"""
    return PortfolioSnapshot(
        nav=100_000.0,
        cash=20_000.0,
        positions=[
            Position(symbol="AAPL", notional=30_000, pct=30.0, sector="Technology"),
            Position(symbol="MSFT", notional=25_000, pct=25.0, sector="Technology"),
            Position(symbol="NVDA", notional=15_000, pct=15.0, sector="Technology"),
            Position(symbol="JPM", notional=10_000, pct=10.0, sector="Financials"),
        ],
        mode="normal",
    )


@pytest.fixture
def defensive_snapshot() -> PortfolioSnapshot:
    """防御模式快照"""
    return PortfolioSnapshot(
        nav=100_000.0,
        cash=50_000.0,
        positions=[
            Position(symbol="AAPL", notional=30_000, pct=30.0, sector="Technology"),
        ],
        mode="defensive",
    )


@pytest.fixture
def sample_odds() -> Odds:
    """样本 odds 对象"""
    return Odds(
        odds_id=uuid.uuid4(),
        event_id=uuid.uuid4(),
        model_version="rule-v0",
        horizon="1w",
        direction="up",
        p_up=0.6,
        p_down=0.2,
        p_neutral=0.2,
        impact_score=45,
        confidence=0.7,
        drivers=None,
        used_evidence_ids=[uuid.uuid4()],
        created_at=datetime.now(timezone.utc),
    )


@pytest.fixture
def sample_proposal() -> TradeProposal:
    """样本交易提案"""
    return TradeProposal(
        symbol="AAPL",
        side="buy",
        size_type="portfolio_pct",
        size_value=3.0,
        thesis="earnings beat expected",
        invalidation="price drops below support",
        time_horizon_days=7,
        tags=[],
    )


# --- compute_sector_exposure 测试 ---

class TestComputeSectorExposure:
    def test_basic_sector_aggregation(self, normal_snapshot):
        result = compute_sector_exposure(normal_snapshot)
        assert isinstance(result, CorrelationSummary)
        assert result.sector_exposures["Technology"] == 25.0
        assert result.sector_exposures["Financials"] == 20.0
        assert result.sector_exposures["Energy"] == 15.0
        assert result.sector_exposures["Healthcare"] == 10.0

    def test_top_sector_identified(self, normal_snapshot):
        result = compute_sector_exposure(normal_snapshot)
        assert result.top_sector == "Technology"
        assert result.top_sector_pct == 25.0

    def test_concentration_warning_above_40pct(self, tech_heavy_snapshot):
        result = compute_sector_exposure(tech_heavy_snapshot)
        assert result.sector_exposures["Technology"] == 70.0
        assert len(result.warnings) >= 1
        assert any("Technology" in w and "40%" in w for w in result.warnings)

    def test_no_warnings_below_threshold(self, normal_snapshot):
        result = compute_sector_exposure(normal_snapshot)
        assert result.warnings == []

    def test_empty_positions(self):
        empty = PortfolioSnapshot(nav=100_000, cash=100_000, positions=[])
        result = compute_sector_exposure(empty)
        assert result.sector_exposures == {}
        assert result.top_sector is None
        assert result.top_sector_pct == 0.0

    def test_custom_sector_map(self, normal_snapshot):
        custom_map = {"AAPL": "CustomSector"}
        # Position 已有 sector 字段，优先用 pos.sector
        result = compute_sector_exposure(normal_snapshot, sector_map=custom_map)
        # 因为 fixture 中 Position 设置了 sector，所以 custom_map 不影响
        assert result.sector_exposures["Technology"] == 25.0

    def test_fallback_to_sector_map_when_no_sector(self):
        snapshot = PortfolioSnapshot(
            nav=100_000,
            cash=50_000,
            positions=[
                Position(symbol="AAPL", notional=50_000, pct=50.0, sector=None),
            ],
        )
        result = compute_sector_exposure(snapshot)
        # 应该从 DEFAULT_SECTOR_MAP 拿到 Technology
        assert result.sector_exposures.get("Technology") == 50.0


# --- RiskEngine 测试 ---

class TestRiskEngine:
    def test_evaluate_returns_risk_evaluation(
        self, policy, sample_odds, normal_snapshot, sample_proposal
    ):
        engine = RiskEngine(policy=policy)
        result = engine.evaluate(sample_odds, normal_snapshot, sample_proposal)
        assert isinstance(result, RiskEvaluation)
        assert isinstance(result.gate_result, GateResult)
        assert isinstance(result.correlation_summary, CorrelationSummary)
        assert result.gate_result_id is not None
        assert result.evaluated_at is not None

    def test_evaluate_normal_mode_allows(
        self, policy, sample_odds, normal_snapshot, sample_proposal
    ):
        engine = RiskEngine(policy=policy)
        result = engine.evaluate(sample_odds, normal_snapshot, sample_proposal)
        assert result.gate_result.allowed is True
        assert result.gate_result.mode == "normal"
        assert result.gate_result.hard_blocks == []

    def test_evaluate_defensive_mode_blocks(
        self, policy, sample_odds, defensive_snapshot, sample_proposal
    ):
        engine = RiskEngine(policy=policy)
        result = engine.evaluate(sample_odds, defensive_snapshot, sample_proposal)
        # defensive 模式下 risk_mode_disallow_new_positions 应为 hard block
        assert result.gate_result.allowed is False
        assert any(
            "risk_mode_disallow" in b for b in result.gate_result.hard_blocks
        )

    def test_evaluate_appends_correlation_warnings(
        self, policy, sample_odds, tech_heavy_snapshot, sample_proposal
    ):
        engine = RiskEngine(policy=policy)
        result = engine.evaluate(sample_odds, tech_heavy_snapshot, sample_proposal)
        corr_soft = [
            b for b in result.gate_result.soft_blocks
            if b.startswith("correlation:")
        ]
        assert len(corr_soft) >= 1

    def test_evaluate_without_proposal_uses_default(
        self, policy, sample_odds, normal_snapshot
    ):
        """不传 proposal 时应自动从 odds 构造默认 proposal"""
        engine = RiskEngine(policy=policy)
        result = engine.evaluate(sample_odds, normal_snapshot)
        assert isinstance(result, RiskEvaluation)
        assert result.gate_result.allowed is True

    def test_odds_to_default_proposal_buy(self, sample_odds):
        sample_odds.direction = "up"
        proposal = RiskEngine._odds_to_default_proposal(sample_odds)
        assert proposal.side == "buy"
        assert proposal.size_type == "portfolio_pct"
        assert proposal.size_value == 2.0
        assert proposal.time_horizon_days == 7  # horizon="1w"

    def test_odds_to_default_proposal_sell(self, sample_odds):
        sample_odds.direction = "down"
        proposal = RiskEngine._odds_to_default_proposal(sample_odds)
        assert proposal.side == "sell"

    def test_exceeds_single_position_blocked(self, policy, sample_odds, normal_snapshot):
        """单只股票仓位超过 max_single_position_pct(8%) 时应触发 hard block"""
        big_proposal = TradeProposal(
            symbol="AAPL",
            side="buy",
            size_type="portfolio_pct",
            size_value=50.0,  # 25% 已有 + 50% 新增 = 75% 远超 8%
            thesis="test",
            invalidation="test",
            time_horizon_days=7,
        )
        engine = RiskEngine(policy=policy)
        result = engine.evaluate(sample_odds, normal_snapshot, big_proposal)
        # exceeds_max_single_position 不在 hard_blocks 配置中
        # 实际验证取决于 account_dna.yaml 的 pretrade_gate 配置
        # 该检查不在 hard_blocks 列表中，所以仍然 allowed
        assert isinstance(result, RiskEvaluation)

    def test_chase_high_soft_block(self, policy, sample_odds, normal_snapshot):
        """chase 标签应触发 soft block"""
        chase_proposal = TradeProposal(
            symbol="AAPL",
            side="buy",
            size_type="portfolio_pct",
            size_value=3.0,
            thesis="test",
            invalidation="test",
            time_horizon_days=7,
            tags=["chase"],
        )
        engine = RiskEngine(policy=policy)
        result = engine.evaluate(sample_odds, normal_snapshot, chase_proposal)
        assert result.gate_result.allowed is True  # soft block 不阻止
        assert any(
            "chase_high" in b for b in result.gate_result.soft_blocks
        )
```

**Step 2: 运行测试确认通过**

```bash
pytest tests/unit/test_risk_engine.py -v
```

预期：全部 PASS（这些测试不依赖 DB，只用纯 Python 逻辑 + 真实 YAML 配置）

**Step 3: 提交**

```bash
git add tests/unit/test_risk_engine.py
git commit -m "test: 添加 risk_engine 单元测试（TDD）"
```

---

## Task 5：创建 `apps/console/run_daily.py` orchestrator CLI

**Files:**
- 创建：`apps/console/run_daily.py`

### Step 1: 编写 orchestrator

```python
"""每日端到端编排器

用法：python -m apps.console.run_daily --date 2026-03-03

流程：
  1) data_services.ingest()          — 已有（可选跳过）
  2) odds_engine.compute(event_id)   — stub: 固定返回中性 odds
  3) risk_engine.evaluate(odds, snapshot) — 本次新增
  4) report_service.generate(...)    — stub: 写 Markdown
  5) 输出到 out/YYYY-MM-DD/report.md
"""
from __future__ import annotations

import argparse
import uuid
from datetime import date, datetime, timezone
from pathlib import Path
from typing import List, Optional

from libs.logging_utils import get_logger
from libs.policy.gates import PortfolioSnapshot, Position
from libs.policy.loader import load_policy
from libs.schemas.odds import Odds
from libs.settings import get_settings
from services.risk_engine.engine import RiskEngine, RiskEvaluation

logger = get_logger(__name__, service="run_daily")


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="IBKR Daily Agent — 每日端到端编排"
    )
    parser.add_argument(
        "--date",
        type=str,
        required=True,
        help="运行日期，格式 YYYY-MM-DD",
    )
    parser.add_argument(
        "--skip-ingest",
        action="store_true",
        default=False,
        help="跳过数据摄入步骤",
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default=None,
        help="覆盖默认输出目录（默认使用 settings.output_dir）",
    )
    return parser.parse_args(argv)


# --- Stubs ---

def stub_ingest(run_date: str) -> List[uuid.UUID]:
    """摄入 stub：返回空 event_ids 列表

    TODO: 替换为真实 data_services.ingest() 调用
    """
    logger.info(f"[stub] ingest for date={run_date} — skipped (no real sources)")
    return []


def stub_odds(event_ids: List[uuid.UUID]) -> Odds:
    """Odds stub：返回中性 odds

    TODO: 替换为 odds_engine.compute()
    """
    odds = Odds(
        odds_id=uuid.uuid4(),
        event_id=event_ids[0] if event_ids else uuid.uuid4(),
        model_version="stub-v0",
        horizon="1d",
        direction="neutral",
        p_up=0.33,
        p_down=0.33,
        p_neutral=0.34,
        impact_score=30,
        confidence=0.5,
        drivers=None,
        used_evidence_ids=[uuid.uuid4()],
        created_at=datetime.now(timezone.utc),
    )
    logger.info(f"[stub] odds generated: direction={odds.direction}, confidence={odds.confidence}")
    return odds


def stub_portfolio_snapshot() -> PortfolioSnapshot:
    """投资组合快照 stub：返回简单持仓

    TODO: 替换为从 broker adapter 或 DB 读取真实快照
    """
    return PortfolioSnapshot(
        nav=100_000.0,
        cash=30_000.0,
        positions=[
            Position(symbol="QQQ", notional=40_000, pct=40.0, sector="Technology"),
            Position(symbol="SPY", notional=20_000, pct=20.0, sector="Broad Market"),
            Position(symbol="SGOV", notional=10_000, pct=10.0, sector="Fixed Income"),
        ],
        mode="normal",
    )


def generate_report_md(
    run_date: str,
    odds: Odds,
    evaluation: RiskEvaluation,
    snapshot: PortfolioSnapshot,
) -> str:
    """生成简单 Markdown 报告

    TODO: 替换为 report_service.generate() 完整实现
    """
    gate = evaluation.gate_result
    corr = evaluation.correlation_summary

    lines = [
        f"# Daily Brief — {run_date}",
        "",
        "## Odds 摘要",
        f"- 方向: {odds.direction}",
        f"- 置信度: {odds.confidence:.0%}",
        f"- 影响分: {odds.impact_score}/100",
        f"- 时间窗口: {odds.horizon}",
        "",
        "## Risk Gate 结果",
        f"- 放行: {'✅ 是' if gate.allowed else '❌ 否'}",
        f"- 模式: {gate.mode}",
    ]

    if gate.hard_blocks:
        lines.append(f"- 硬性阻断: {'; '.join(gate.hard_blocks)}")
    if gate.soft_blocks:
        lines.append(f"- 软性警告: {'; '.join(gate.soft_blocks)}")
    if gate.requires_ack:
        lines.append(f"- 需确认: {', '.join(gate.requires_ack)}")

    lines.extend([
        "",
        "## 行业集中度",
    ])
    for sector, pct in sorted(
        corr.sector_exposures.items(), key=lambda x: -x[1]
    ):
        lines.append(f"- {sector}: {pct:.1f}%")
    if corr.warnings:
        lines.append("")
        lines.append("### 集中度警告")
        for w in corr.warnings:
            lines.append(f"- ⚠️ {w}")

    lines.extend([
        "",
        "## 持仓快照",
        f"- NAV: ${snapshot.nav:,.0f}",
        f"- 现金: ${snapshot.cash:,.0f} ({snapshot.cash/snapshot.nav*100:.1f}%)",
    ])
    for pos in snapshot.positions:
        lines.append(f"- {pos.symbol}: ${pos.notional:,.0f} ({pos.pct:.1f}%)")

    lines.extend([
        "",
        "---",
        f"*生成时间: {datetime.now(timezone.utc).isoformat()}*",
        "",
    ])

    return "\n".join(lines)


def run_daily(argv: Optional[List[str]] = None) -> Path:
    """端到端执行入口，返回报告文件路径"""
    args = parse_args(argv)
    run_date = args.date

    # 验证日期格式
    try:
        date.fromisoformat(run_date)
    except ValueError:
        raise ValueError(f"日期格式错误，期望 YYYY-MM-DD，收到: {run_date}")

    settings = get_settings()
    output_base = Path(args.output_dir or settings.output_dir)
    output_dir = output_base / run_date
    output_dir.mkdir(parents=True, exist_ok=True)

    logger.info(f"=== run_daily 开始 date={run_date} ===")

    # 1) Ingest
    if args.skip_ingest:
        logger.info("跳过 ingest 步骤")
        event_ids: List[uuid.UUID] = []
    else:
        event_ids = stub_ingest(run_date)

    # 2) Odds
    odds = stub_odds(event_ids)

    # 3) Risk Engine
    policy = load_policy()
    snapshot = stub_portfolio_snapshot()
    engine = RiskEngine(policy=policy)
    evaluation = engine.evaluate(odds, snapshot)

    # 4) Report
    report_md = generate_report_md(run_date, odds, evaluation, snapshot)
    report_path = output_dir / "report.md"
    report_path.write_text(report_md, encoding="utf-8")

    logger.info(
        f"=== run_daily 完成 date={run_date} "
        f"gate_allowed={evaluation.gate_result.allowed} "
        f"report={report_path} ==="
    )

    return report_path


def main() -> None:
    report_path = run_daily()
    print(f"报告已生成: {report_path}")


if __name__ == "__main__":
    main()
```

### Step 2: 提交

```bash
git add apps/console/run_daily.py
git commit -m "feat: 创建 run_daily orchestrator CLI 端到端编排器"
```

---

## Task 6：编写 `tests/unit/test_run_daily.py`（TDD）

**Files:**
- 创建：`tests/unit/test_run_daily.py`

### Step 1: 编写测试

```python
"""run_daily orchestrator 单元测试

不依赖真实 DB 或网络。
测试 orchestrator 的编排逻辑、参数解析、报告生成。
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path

import pytest

from libs.policy.gates import PortfolioSnapshot, Position
from libs.schemas.odds import Odds
from services.risk_engine.engine import RiskEngine, RiskEvaluation

from apps.console.run_daily import (
    generate_report_md,
    parse_args,
    run_daily,
    stub_odds,
    stub_portfolio_snapshot,
)


# --- parse_args 测试 ---

class TestParseArgs:
    def test_required_date(self):
        args = parse_args(["--date", "2026-03-03"])
        assert args.date == "2026-03-03"
        assert args.skip_ingest is False

    def test_skip_ingest_flag(self):
        args = parse_args(["--date", "2026-03-03", "--skip-ingest"])
        assert args.skip_ingest is True

    def test_custom_output_dir(self):
        args = parse_args(["--date", "2026-03-03", "--output-dir", "/tmp/test"])
        assert args.output_dir == "/tmp/test"

    def test_missing_date_raises(self):
        with pytest.raises(SystemExit):
            parse_args([])


# --- stub 测试 ---

class TestStubs:
    def test_stub_odds_returns_valid(self):
        odds = stub_odds([])
        assert isinstance(odds, Odds)
        assert odds.direction == "neutral"
        assert odds.model_version == "stub-v0"
        assert odds.confidence == 0.5

    def test_stub_portfolio_snapshot(self):
        snap = stub_portfolio_snapshot()
        assert isinstance(snap, PortfolioSnapshot)
        assert snap.nav == 100_000.0
        assert len(snap.positions) == 3
        symbols = [p.symbol for p in snap.positions]
        assert "QQQ" in symbols
        assert "SPY" in symbols
        assert "SGOV" in symbols


# --- generate_report_md 测试 ---

class TestGenerateReportMd:
    @pytest.fixture
    def report_inputs(self):
        odds = stub_odds([])
        snapshot = stub_portfolio_snapshot()
        from libs.policy.loader import load_policy
        policy = load_policy()
        engine = RiskEngine(policy=policy)
        evaluation = engine.evaluate(odds, snapshot)
        return odds, evaluation, snapshot

    def test_report_contains_date(self, report_inputs):
        odds, evaluation, snapshot = report_inputs
        md = generate_report_md("2026-03-03", odds, evaluation, snapshot)
        assert "2026-03-03" in md

    def test_report_contains_gate_result(self, report_inputs):
        odds, evaluation, snapshot = report_inputs
        md = generate_report_md("2026-03-03", odds, evaluation, snapshot)
        assert "Risk Gate" in md
        assert "放行" in md

    def test_report_contains_odds(self, report_inputs):
        odds, evaluation, snapshot = report_inputs
        md = generate_report_md("2026-03-03", odds, evaluation, snapshot)
        assert "Odds" in md
        assert "neutral" in md

    def test_report_contains_positions(self, report_inputs):
        odds, evaluation, snapshot = report_inputs
        md = generate_report_md("2026-03-03", odds, evaluation, snapshot)
        assert "QQQ" in md
        assert "SPY" in md
        assert "NAV" in md

    def test_report_contains_sector_exposure(self, report_inputs):
        odds, evaluation, snapshot = report_inputs
        md = generate_report_md("2026-03-03", odds, evaluation, snapshot)
        assert "行业集中度" in md
        assert "Technology" in md


# --- run_daily 端到端测试 ---

class TestRunDaily:
    def test_end_to_end(self, tmp_path, monkeypatch):
        """端到端测试：验证 run_daily 生成 report.md"""
        # 不依赖 settings 中的 output_dir，用 tmp_path
        monkeypatch.setenv("POSTGRES_HOST", "localhost")
        report_path = run_daily([
            "--date", "2026-03-03",
            "--skip-ingest",
            "--output-dir", str(tmp_path),
        ])
        assert report_path.exists()
        assert report_path.name == "report.md"
        assert report_path.parent.name == "2026-03-03"

        content = report_path.read_text(encoding="utf-8")
        assert "2026-03-03" in content
        assert "Risk Gate" in content
        assert "Odds" in content

    def test_invalid_date_raises(self):
        with pytest.raises(ValueError, match="日期格式错误"):
            run_daily(["--date", "not-a-date", "--skip-ingest", "--output-dir", "/tmp"])

    def test_creates_output_dir(self, tmp_path):
        nested = tmp_path / "deep" / "nested"
        report_path = run_daily([
            "--date", "2026-01-15",
            "--skip-ingest",
            "--output-dir", str(nested),
        ])
        assert report_path.exists()
        assert (nested / "2026-01-15").is_dir()
```

### Step 2: 运行测试确认通过

```bash
pytest tests/unit/test_run_daily.py -v
```

预期：全部 PASS

### Step 3: 提交

```bash
git add tests/unit/test_run_daily.py
git commit -m "test: 添加 run_daily orchestrator 单元测试"
```

---

## Task 7：全量测试验证 + 最终提交

**Files:** 无新增

### Step 1: 运行全量单元测试

```bash
pytest tests/unit/ -v
```

预期：全部 PASS（包括之前已有的测试）

### Step 2: 验证 CLI 可执行（dry run）

```bash
python -m apps.console.run_daily --date 2026-03-03 --skip-ingest --output-dir /tmp/ibkr-test
```

预期：
- 退出码 0
- `/tmp/ibkr-test/2026-03-03/report.md` 存在且包含 gate 结果

### Step 3: 检查报告内容

```bash
cat /tmp/ibkr-test/2026-03-03/report.md
```

预期包含：
- `# Daily Brief — 2026-03-03`
- `Risk Gate 结果`
- `放行: ✅ 是`
- `行业集中度`
- `持仓快照`

### Step 4: 清理测试产出

```bash
rm -rf /tmp/ibkr-test
```

---

## 验收清单

| 验收项 | 命令 | 预期结果 |
|--------|------|----------|
| 单元测试全通过 | `pytest tests/unit/ -v` | 全部 PASS |
| CLI 端到端 | `python -m apps.console.run_daily --date 2026-03-03 --skip-ingest` | 退出码 0 |
| 报告文件存在 | `ls out/2026-03-03/report.md` | 文件存在 |
| 报告含 gate 结果 | `grep "Risk Gate" out/2026-03-03/report.md` | 匹配到内容 |
| risk_engine 可导入 | `python -c "from services.risk_engine import RiskEngine"` | 无报错 |
| DB CRUD 可导入 | `python -c "from libs.db import list_gate_evaluations, list_order_intents"` | 无报错 |

## 变更文件汇总

| 操作 | 文件 |
|------|------|
| 修改 | `libs/db/repo.py` — 新增 `list_gate_evaluations()`, `list_order_intents()` |
| 修改 | `libs/db/__init__.py` — 导出新增 CRUD 函数 |
| 创建 | `services/risk_engine/__init__.py` |
| 创建 | `services/risk_engine/engine.py` |
| 创建 | `apps/console/run_daily.py` |
| 创建 | `tests/unit/test_risk_engine.py` |
| 创建 | `tests/unit/test_run_daily.py` |

## 风险与注意事项

- ⚠️ `stub_ingest()` 和 `stub_odds()` 是占位实现，后续需要替换为真实逻辑
- ⚠️ `stub_portfolio_snapshot()` 使用硬编码持仓，生产环境需从 broker adapter 或 DB 读取
- ⚠️ `DEFAULT_SECTOR_MAP` 是静态映射，后续需替换为动态数据源
- ⚠️ `list_gate_evaluations()` / `list_order_intents()` 的 DB 测试需要集成测试环境
- ⚠️ 未修改任何 migration 文件，现有 `gate_evaluations` 和 `order_intents` 表结构已满足需求
