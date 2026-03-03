"""调仓系统核心数据模型。"""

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
    base_weights_on: Dict[str, float] = Field(
        default_factory=lambda: {"QQQ": 0.65, "SPY": 0.25, "SGOV": 0.10}
    )
    base_weights_off: Dict[str, float] = Field(
        default_factory=lambda: {"QQQ": 0.45, "SPY": 0.25, "SGOV": 0.30}
    )
    drawdown_overrides: Dict[DrawdownLevel, Dict[str, float]] = Field(
        default_factory=dict
    )


class RebalanceState(BaseModel):
    trend: TrendState
    drawdown: DrawdownLevel = DrawdownLevel.NONE
    insurance: InsuranceMode = InsuranceMode.NORMAL
    spy_peak: float | None = None
    triggered_drawdown_levels: Set[DrawdownLevel] = Field(default_factory=set)
    updated_at: datetime | None = None
