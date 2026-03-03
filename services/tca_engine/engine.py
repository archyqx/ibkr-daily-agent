"""TCA 引擎 — 记录滑点与执行质量。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID, uuid4

from libs.schemas.tca import TCAMetrics


@dataclass
class TCAEngine:
    """交易成本分析引擎（MVP 阶段）。"""

    def compute_slippage_bps(self, fill_price: float, signal_price: float) -> float:
        """计算滑点（基点）。"""
        if signal_price <= 0:
            raise ValueError("signal_price 必须为正数")
        return round((fill_price - signal_price) / signal_price * 10000, 2)

    def record_execution(
        self,
        order_intent_id: UUID,
        signal_time: datetime,
        signal_price: float,
        fill_time: datetime,
        fill_price: float,
        quantity: float,
        side: str,
    ) -> TCAMetrics:
        """记录执行详情。"""
        slippage_bps = self.compute_slippage_bps(fill_price, signal_price)

        return TCAMetrics(
            tca_id=uuid4(),
            intent_id=order_intent_id,
            ts=fill_time,
            signal_price=signal_price,
            decision_price=signal_price,
            arrival_price=fill_price,
            mid_price=signal_price,
            vwap_price=None,
            benchmark_type="mid",
            slippage_bps=slippage_bps,
            implementation_shortfall_bps=slippage_bps,
            notes=f"side={side}, quantity={quantity}",
        )
