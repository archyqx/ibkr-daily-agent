"""趋势-回撤-保险丝三层状态机。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TypedDict, cast

import yaml

from libs.rebalancer.schemas import (
    DrawdownLevel,
    InsuranceMode,
    RebalanceConfig,
    TrendState,
)


class DrawdownWeights(TypedDict):
    d15: dict[str, float]
    d25: dict[str, float]
    d35: dict[str, float]
    d45: dict[str, float]


class WeightsConfig(TypedDict):
    risk_on: dict[str, float]
    risk_off: dict[str, float]
    drawdown: DrawdownWeights


class RebalanceSection(TypedDict):
    threshold: float


class FxSection(TypedDict):
    usdcny_low: float
    usdcny_high: float


class StateMachineYaml(TypedDict):
    rebalance: RebalanceSection
    fx: FxSection
    weights: WeightsConfig


@dataclass
class RebalanceStateMachine:
    """基于 MA200 趋势 + SPY 回撤 + 组合软保险丝的状态机。"""

    config: RebalanceConfig

    @classmethod
    def from_yaml(cls, path: str) -> RebalanceStateMachine:
        """从 YAML 配置加载状态机。"""
        with open(path, "r", encoding="utf-8") as f:
            raw = cast(StateMachineYaml, yaml.safe_load(f))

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

    def update_trend(
        self, spy_close: float, qqq_close: float, ma200_spy: float, ma200_qqq: float
    ) -> TrendState:
        """双指数都在 MA200 上方才 risk-on。"""
        return (
            TrendState.ON
            if (spy_close > ma200_spy and qqq_close > ma200_qqq)
            else TrendState.OFF
        )

    def update_drawdown(self, spy_peak: float, spy_current: float) -> DrawdownLevel:
        """从高到低判定回撤档位。"""
        if spy_peak <= 0:
            raise ValueError("spy_peak 必须为正数")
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

    def update_insurance(self, portfolio_drawdown: float) -> InsuranceMode:
        """组合回撤超过 50% 进入 REDUCE 模式。"""
        return (
            InsuranceMode.REDUCE if portfolio_drawdown >= 0.50 else InsuranceMode.NORMAL
        )

    def get_target_weights(
        self, trend: TrendState, drawdown: DrawdownLevel, insurance: InsuranceMode
    ) -> dict[str, float]:
        """先基于趋势选底仓，再用回撤档位覆盖，最后应用保险丝减仓。"""
        base = dict(
            self.config.base_weights_on
            if trend == TrendState.ON
            else self.config.base_weights_off
        )
        if drawdown in self.config.drawdown_overrides:
            base = dict(self.config.drawdown_overrides[drawdown])
        if insurance == InsuranceMode.REDUCE:
            reduce_step = 0.05
            base["QQQ"] = max(base.get("QQQ", 0.0) - reduce_step, 0.0)
            base["SGOV"] = min(base.get("SGOV", 0.0) + reduce_step, 1.0)
        total = sum(base.values())
        if total <= 0:
            raise ValueError("目标权重之和必须为正数")
        return {k: v / total for k, v in base.items()}
