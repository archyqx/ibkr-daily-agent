"""调仓系统核心数据模型。"""

from __future__ import annotations

from datetime import datetime
from enum import Enum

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


class FxConfig(BaseModel):
    """换汇配置。"""

    usdcny_low: float = 6.9
    usdcny_high: float = 7.4
    tranche_ratio: float = 0.25
    commission_rate: float = 0.001
    commission_fixed: float = 2.0


class RebalanceConfig(BaseModel):
    rebalance_threshold: float = 0.08
    fx: FxConfig = Field(default_factory=FxConfig)
    symbol_mapping: dict[str, str] = Field(
        default_factory=lambda: {
            "qqq_etf": "QQQM",
            "spy_etf": "SPY",
            "cash_etf": "SGOV",
        }
    )
    base_weights_on: dict[str, float] = Field(
        default_factory=lambda: {"qqq_etf": 0.65, "spy_etf": 0.25, "cash_etf": 0.10}
    )
    base_weights_off: dict[str, float] = Field(
        default_factory=lambda: {"qqq_etf": 0.45, "spy_etf": 0.25, "cash_etf": 0.30}
    )
    drawdown_overrides: dict[DrawdownLevel, dict[str, float]] = Field(
        default_factory=dict
    )

    def resolve_symbol(self, logical_name: str) -> str:
        """将逻辑名称转换为实际交易代码。"""
        return self.symbol_mapping.get(logical_name, logical_name)

    def resolve_weights(self, weights: dict[str, float]) -> dict[str, float]:
        """将逻辑权重转换为实际交易代码权重。"""
        return {self.resolve_symbol(k): v for k, v in weights.items()}


class RebalanceState(BaseModel):
    trend: TrendState
    drawdown: DrawdownLevel = DrawdownLevel.NONE
    insurance: InsuranceMode = InsuranceMode.NORMAL
    spy_peak: float | None = None
    triggered_drawdown_levels: set[DrawdownLevel] = Field(default_factory=set)
    updated_at: datetime | None = None
