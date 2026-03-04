"""TCA 分析 - 交易成本分析。"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


@dataclass
class TCAMetrics:
    """TCA 指标。"""

    tca_id: UUID = field(default_factory=uuid4)
    order_id: Optional[str] = None
    symbol: str = ""
    side: str = ""
    quantity: float = 0.0

    # 成交价格
    order_price: float = 0.0  # 下单时价格
    fill_price: float = 0.0  # 实际成交价
    vwap: float = 0.0  # 成交量加权平均价

    # 滑点分析
    slippage_bps: float = 0.0  # 滑点（基点）
    slippage_usd: float = 0.0  # 滑点（美元）
    slippage_pct: float = 0.0  # 滑点（百分比）

    # 市场冲击
    market_impact_bps: float = 0.0  # 市场冲击（基点）
    market_impact_usd: float = 0.0  # 市场冲击（美元）

    # 时机成本
    timing_cost_bps: float = 0.0  # 时机成本（基点）
    timing_cost_usd: float = 0.0  # 时机成本（美元）

    # 总成本
    total_cost_bps: float = 0.0  # 总成本（基点）
    total_cost_usd: float = 0.0  # 总成本（美元）

    # 执行质量评分
    execution_score: float = 0.0  # 0-100
    execution_rating: str = ""  # Excellent/Good/Fair/Poor

    # 时间戳
    analyzed_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class TCAMetricsSchema(BaseModel):
    """TCA 指标 Schema（用于数据库存储）。"""

    tca_id: UUID
    order_id: Optional[str]
    symbol: str
    side: str
    quantity: float
    order_price: float
    fill_price: float
    vwap: float
    slippage_bps: float
    slippage_usd: float
    slippage_pct: float
    market_impact_bps: float
    market_impact_usd: float
    timing_cost_bps: float
    timing_cost_usd: float
    total_cost_bps: float
    total_cost_usd: float
    execution_score: float
    execution_rating: str
    analyzed_at: datetime

    class Config:
        arbitrary_types_allowed = True


class TCAAnalyzer:
    """TCA 分析器。"""

    def __init__(self, use_db: bool = True):
        self._use_db = use_db
        self._analysis_history: list[TCAMetrics] = []

    def calculate_slippage(
        self,
        order_price: float,
        fill_price: float,
        quantity: float,
        side: str,
    ) -> dict[str, float]:
        """
        计算滑点。

        滑点 = 实际成交价 - 下单时价格

        Args:
            order_price: 下单时价格
            fill_price: 实际成交价
            quantity: 成交数量
            side: 买卖方向 (buy/sell)

        Returns:
            dict: slippage_bps, slippage_usd, slippage_pct
        """
        if order_price <= 0:
            return {
                "slippage_bps": 0.0,
                "slippage_usd": 0.0,
                "slippage_pct": 0.0,
            }

        # 计算价格差异
        if side == "buy":
            # 买入：实际成交价高于订单价为负滑点
            price_diff = fill_price - order_price
        else:
            # 卖出：实际成交价低于订单价为负滑点
            price_diff = order_price - fill_price

        slippage_usd = price_diff * quantity
        slippage_pct = (price_diff / order_price) * 100
        slippage_bps = slippage_pct * 100  # 1% = 100bps

        return {
            "slippage_bps": slippage_bps,
            "slippage_usd": slippage_usd,
            "slippage_pct": slippage_pct,
        }

    def calculate_market_impact(
        self,
        order_value: float,
        daily_volume: float,
        daily_vwap: float,
        fill_price: float,
        quantity: float,
        side: str,
    ) -> dict[str, float]:
        """
        计算市场冲击。

        市场冲击 = 订单对市场价格的影响

        Args:
            order_value: 订单金额
            daily_volume: 当日成交量
            daily_vwap: 当日 VWAP
            fill_price: 实际成交价
            quantity: 成交数量

        Returns:
            dict: market_impact_bps, market_impact_usd
        """
        if daily_vwap <= 0 or daily_volume <= 0:
            return {
                "market_impact_bps": 0.0,
                "market_impact_usd": 0.0,
            }

        # 计算订单占当日成交量的比例
        participation_rate = (quantity / daily_volume) * 100

        # 简化版市场冲击模型
        # 实际应使用更复杂的模型（如 Almgren-Chriss）
        impact_bps = participation_rate * 10  # 简化假设

        if side == "buy":
            # 买入推高价格
            impact_usd = (fill_price - daily_vwap) * quantity
        else:
            # 卖出压低价格
            impact_usd = (daily_vwap - fill_price) * quantity

        return {
            "market_impact_bps": impact_bps,
            "market_impact_usd": impact_usd,
        }

    def calculate_timing_cost(
        self,
        order_price: float,
        arrival_price: float,
        quantity: float,
        side: str,
    ) -> dict[str, float]:
        """
        计算时机成本。

        时机成本 = 下单时价格 - 到达时价格

        Args:
            order_price: 下单时价格
            arrival_price: 订单到达市场时的价格
            quantity: 成交数量
            side: 买卖方向

        Returns:
            dict: timing_cost_bps, timing_cost_usd
        """
        if arrival_price <= 0:
            return {
                "timing_cost_bps": 0.0,
                "timing_cost_usd": 0.0,
            }

        if side == "buy":
            # 买入：价格上涨为成本
            price_diff = order_price - arrival_price
        else:
            # 卖出：价格下跌为成本
            price_diff = arrival_price - order_price

        timing_cost_usd = price_diff * quantity
        timing_cost_pct = (price_diff / arrival_price) * 100
        timing_cost_bps = timing_cost_pct * 100

        return {
            "timing_cost_bps": timing_cost_bps,
            "timing_cost_usd": timing_cost_usd,
        }

    def calculate_execution_score(
        self,
        slippage_bps: float,
        market_impact_bps: float,
        timing_cost_bps: float,
        benchmark_bps: float = 50.0,
    ) -> tuple[float, str]:
        """
        计算执行质量评分。

        Args:
            slippage_bps: 滑点（基点）
            market_impact_bps: 市场冲击（基点）
            timing_cost_bps: 时机成本（基点）
            benchmark_bps: 基准成本（基点，默认 50bps）

        Returns:
            (score, rating): 评分 (0-100), 评级
        """
        # 总成本
        total_cost_bps = (
            abs(slippage_bps) + abs(market_impact_bps) + abs(timing_cost_bps)
        )

        # 评分：成本越低分越高
        if total_cost_bps <= benchmark_bps * 0.5:
            score = 95.0
            rating = "Excellent"
        elif total_cost_bps <= benchmark_bps:
            # 线性插值 75-95
            score = 75.0 + 20.0 * (1.0 - total_cost_bps / benchmark_bps)
            rating = "Good"
        elif total_cost_bps <= benchmark_bps * 2.0:
            # 线性插值 50-75
            score = 50.0 + 25.0 * (1.0 - total_cost_bps / (benchmark_bps * 2.0))
            rating = "Fair"
        else:
            score = max(0.0, 50.0 - (total_cost_bps - benchmark_bps * 2.0) / 10.0)
            rating = "Poor"

        return round(score, 2), rating

    def analyze_trade(
        self,
        order_id: str,
        symbol: str,
        side: str,
        quantity: float,
        order_price: float,
        fill_price: float,
        arrival_price: Optional[float] = None,
        daily_volume: Optional[float] = None,
        daily_vwap: Optional[float] = None,
    ) -> TCAMetrics:
        """
        分析单笔交易。

        Args:
            order_id: 订单 ID
            symbol: 标的代码
            side: 买卖方向
            quantity: 成交数量
            order_price: 下单时价格
            fill_price: 实际成交价
            arrival_price: 订单到达市场时的价格（可选）
            daily_volume: 当日成交量（可选）
            daily_vwap: 当日 VWAP（可选）

        Returns:
            TCAMetrics: TCA 指标
        """
        # 1. 计算滑点
        slippage = self.calculate_slippage(order_price, fill_price, quantity, side)

        # 2. 计算市场冲击
        if daily_volume and daily_vwap:
            market_impact = self.calculate_market_impact(
                order_value=order_price * quantity,
                daily_volume=daily_volume,
                daily_vwap=daily_vwap,
                fill_price=fill_price,
                quantity=quantity,
                side=side,
            )
        else:
            market_impact = {"market_impact_bps": 0.0, "market_impact_usd": 0.0}

        # 3. 计算时机成本
        if arrival_price:
            timing_cost = self.calculate_timing_cost(
                order_price, arrival_price, quantity, side
            )
        else:
            timing_cost = {"timing_cost_bps": 0.0, "timing_cost_usd": 0.0}

        # 4. 计算总成本
        total_cost_bps = (
            abs(slippage["slippage_bps"])
            + abs(market_impact["market_impact_bps"])
            + abs(timing_cost["timing_cost_bps"])
        )
        total_cost_usd = (
            abs(slippage["slippage_usd"])
            + abs(market_impact["market_impact_usd"])
            + abs(timing_cost["timing_cost_usd"])
        )

        # 5. 计算执行质量评分
        execution_score, execution_rating = self.calculate_execution_score(
            slippage["slippage_bps"],
            market_impact["market_impact_bps"],
            timing_cost["timing_cost_bps"],
        )

        # 6. 创建 TCA 指标
        tca = TCAMetrics(
            order_id=order_id,
            symbol=symbol,
            side=side,
            quantity=quantity,
            order_price=order_price,
            fill_price=fill_price,
            vwap=daily_vwap or fill_price,
            slippage_bps=slippage["slippage_bps"],
            slippage_usd=slippage["slippage_usd"],
            slippage_pct=slippage["slippage_pct"],
            market_impact_bps=market_impact["market_impact_bps"],
            market_impact_usd=market_impact["market_impact_usd"],
            timing_cost_bps=timing_cost["timing_cost_bps"],
            timing_cost_usd=timing_cost["timing_cost_usd"],
            total_cost_bps=total_cost_bps,
            total_cost_usd=total_cost_usd,
            execution_score=execution_score,
            execution_rating=execution_rating,
        )

        # 7. 添加到历史记录
        self._analysis_history.append(tca)

        return tca

    def generate_tca_report(
        self,
        order_id: str,
        include_breakdown: bool = True,
    ) -> dict[str, Any]:
        """
        生成 TCA 报告。

        Args:
            order_id: 订单 ID
            include_breakdown: 是否包含明细

        Returns:
            dict: TCA 报告
        """
        # 查找对应订单的 TCA
        tca = next((t for t in self._analysis_history if t.order_id == order_id), None)

        if not tca:
            return {"error": f"未找到订单 {order_id} 的 TCA 分析"}

        report = {
            "order_id": order_id,
            "symbol": tca.symbol,
            "side": tca.side,
            "quantity": tca.quantity,
            "execution_summary": {
                "order_price": tca.order_price,
                "fill_price": tca.fill_price,
                "vwap": tca.vwap,
                "execution_score": tca.execution_score,
                "execution_rating": tca.execution_rating,
            },
            "cost_analysis": {
                "total_cost_bps": tca.total_cost_bps,
                "total_cost_usd": tca.total_cost_usd,
            },
            "analyzed_at": tca.analyzed_at.isoformat(),
        }

        if include_breakdown:
            report["cost_breakdown"] = {
                "slippage": {
                    "bps": tca.slippage_bps,
                    "usd": tca.slippage_usd,
                    "pct": tca.slippage_pct,
                },
                "market_impact": {
                    "bps": tca.market_impact_bps,
                    "usd": tca.market_impact_usd,
                },
                "timing_cost": {
                    "bps": tca.timing_cost_bps,
                    "usd": tca.timing_cost_usd,
                },
            }

        return report

    def get_analysis_history(self, limit: int = 100) -> list[TCAMetrics]:
        """获取分析历史。"""
        return self._analysis_history[-limit:]

    def clear_history(self) -> None:
        """清空分析历史。"""
        self._analysis_history.clear()
