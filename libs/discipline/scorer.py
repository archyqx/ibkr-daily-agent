"""纪律评分系统 - 交易纪律评估。"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


@dataclass
class DisciplineScore:
    """纪律评分。"""

    score_id: UUID = field(default_factory=uuid4)
    order_id: Optional[str] = None
    symbol: str = ""
    trade_date: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    # 分项评分 (0-100)
    plan_adherence_score: float = 0.0  # 计划依从性
    execution_quality_score: float = 0.0  # 执行质量
    risk_respect_score: float = 0.0  # 风险尊重

    # 综合评分
    overall_score: float = 0.0  # 加权平均
    overall_rating: str = ""  # Excellent/Good/Fair/Poor

    # 权重
    plan_adherence_weight: float = 0.4
    execution_quality_weight: float = 0.3
    risk_respect_weight: float = 0.3

    # 违规记录
    rule_violations: list[str] = field(default_factory=list)
    violation_count: int = 0

    # 情绪标签
    emotion_tag: Optional[str] = None  # chase_high, falling_knife, revenge_trading

    # 时间戳
    scored_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class DisciplineScoreSchema(BaseModel):
    """纪律评分 Schema（用于数据库存储）。"""

    score_id: UUID
    order_id: Optional[str]
    symbol: str
    trade_date: datetime
    plan_adherence_score: float
    execution_quality_score: float
    risk_respect_score: float
    overall_score: float
    overall_rating: str
    plan_adherence_weight: float
    execution_quality_weight: float
    risk_respect_weight: float
    rule_violations: list[str]
    violation_count: int
    emotion_tag: Optional[str]
    scored_at: datetime

    class Config:
        arbitrary_types_allowed = True


class DisciplineScorer:
    """纪律评分器。"""

    def __init__(self, use_db: bool = True):
        self._use_db = use_db
        self._score_history: list[DisciplineScore] = []

    def calculate_plan_adherence_score(
        self,
        trade: dict[str, Any],
        plan: dict[str, Any],
    ) -> float:
        """
        计算计划依从性评分。

        评估实际交易与计划的符合程度。

        Args:
            trade: 实际交易信息
            plan: 交易计划

        Returns:
            score: 0-100
        """
        score = 100.0

        # 检查 1: 买卖方向是否一致
        if trade.get("side") != plan.get("side"):
            score -= 30.0

        # 检查 2: 数量是否在计划范围内
        planned_qty = plan.get("quantity", 0)
        actual_qty = trade.get("quantity", 0)
        if planned_qty > 0:
            qty_deviation = abs(actual_qty - planned_qty) / planned_qty
            if qty_deviation > 0.2:  # 偏差超过 20%
                score -= 20.0
            elif qty_deviation > 0.1:  # 偏差超过 10%
                score -= 10.0

        # 检查 3: 价格是否在计划范围内
        planned_price = plan.get("limit_price")
        actual_price = trade.get("fill_price", 0)
        if planned_price and actual_price:
            price_deviation = abs(actual_price - planned_price) / planned_price
            if price_deviation > 0.05:  # 偏差超过 5%
                score -= 15.0

        # 检查 4: 是否在计划时间窗口内执行
        planned_window = plan.get("execution_window")
        if planned_window and len(planned_window) == 2:
            trade_time = trade.get("execution_time", "")
            try:
                # 时间窗口格式：["09:30", "10:30"]
                start_time, end_time = planned_window
                # 简单字符串比较（假设格式为 HH:MM）
                if trade_time < start_time or trade_time > end_time:
                    score -= 10.0
            except Exception:
                pass  # 时间格式错误时不扣分

        return max(0.0, min(100.0, score))

    def calculate_execution_quality_score(
        self,
        trade: dict[str, Any],
        benchmark_vwap: Optional[float] = None,
    ) -> float:
        """
        计算执行质量评分。

        评估交易执行的质量。

        Args:
            trade: 实际交易信息
            benchmark_vwap: 基准 VWAP（可选）

        Returns:
            score: 0-100
        """
        score = 100.0

        # 检查 1: 滑点评估
        slippage_bps = trade.get("slippage_bps", 0)
        if slippage_bps > 50:  # 滑点超过 50bps
            score -= 30.0
        elif slippage_bps > 20:  # 滑点超过 20bps
            score -= 15.0
        elif slippage_bps > 10:  # 滑点超过 10bps
            score -= 5.0

        # 检查 2: 与 VWAP 的比较
        if benchmark_vwap:
            fill_price = trade.get("fill_price", 0)
            side = trade.get("side", "buy")

            if side == "buy":
                # 买入：低于 VWAP 为好
                if fill_price > benchmark_vwap * 1.01:  # 高于 VWAP 1%
                    score -= 20.0
                elif fill_price > benchmark_vwap * 1.005:  # 高于 VWAP 0.5%
                    score -= 10.0
            else:
                # 卖出：高于 VWAP 为好
                if fill_price < benchmark_vwap * 0.99:  # 低于 VWAP 1%
                    score -= 20.0
                elif fill_price < benchmark_vwap * 0.995:  # 低于 VWAP 0.5%
                    score -= 10.0

        # 检查 3: 执行速度
        execution_time_ms = trade.get("execution_time_ms", 0)
        if execution_time_ms > 10000:  # 超过 10 秒
            score -= 10.0

        return max(0.0, min(100.0, score))

    def calculate_risk_respect_score(
        self,
        trade: dict[str, Any],
        policy: dict[str, Any],
    ) -> float:
        """
        计算风险尊重评分。

        评估交易是否遵守风险控制规则。

        Args:
            trade: 实际交易信息
            policy: 风险政策

        Returns:
            score: 0-100
        """
        score = 100.0
        violations = []

        # 检查 1: 是否超过单笔交易上限
        max_single_trade = policy.get("max_single_trade_usd", float("inf"))
        trade_value = trade.get("trade_value", 0)
        if trade_value > max_single_trade:
            score -= 30.0
            violations.append(
                f"单笔交易超限：${trade_value:.2f} > ${max_single_trade:.2f}"
            )

        # 检查 2: 是否超过仓位上限
        max_position_pct = policy.get("max_position_pct", 100.0)
        position_pct = trade.get("position_pct", 0)
        if position_pct > max_position_pct:
            score -= 25.0
            violations.append(
                f"仓位超限：{position_pct:.2f}% > {max_position_pct:.2f}%"
            )

        # 检查 3: 是否在交易时间内
        rth_start = policy.get("rth_start", "09:30")
        rth_end = policy.get("rth_end", "16:00")
        trade_time = trade.get("trade_time", "")
        if trade_time and (trade_time < rth_start or trade_time > rth_end):
            if not policy.get("allow_outside_rth", False):
                score -= 20.0
                violations.append("非交易时间交易")

        # 检查 4: 情绪化交易检测
        emotion_tag = trade.get("emotion_tag")
        if emotion_tag:
            if emotion_tag in ["chase_high", "falling_knife", "revenge_trading"]:
                score -= 25.0
                violations.append(f"情绪化交易：{emotion_tag}")

        # 保存违规记录
        trade["rule_violations"] = violations

        return max(0.0, min(100.0, score))

    def calculate_overall_score(
        self,
        plan_adherence_score: float,
        execution_quality_score: float,
        risk_respect_score: float,
        plan_adherence_weight: float = 0.4,
        execution_quality_weight: float = 0.3,
        risk_respect_weight: float = 0.3,
    ) -> tuple[float, str]:
        """
        计算综合评分。

        Args:
            plan_adherence_score: 计划依从性评分
            execution_quality_score: 执行质量评分
            risk_respect_score: 风险尊重评分
            plan_adherence_weight: 计划依从性权重
            execution_quality_weight: 执行质量权重
            risk_respect_weight: 风险尊重权重

        Returns:
            (overall_score, rating): 综合评分，评级
        """
        # 加权平均
        overall_score = (
            plan_adherence_score * plan_adherence_weight
            + execution_quality_score * execution_quality_weight
            + risk_respect_score * risk_respect_weight
        )

        # 评级
        if overall_score >= 90:
            rating = "Excellent"
        elif overall_score >= 75:
            rating = "Good"
        elif overall_score >= 60:
            rating = "Fair"
        else:
            rating = "Poor"

        return round(overall_score, 2), rating

    def score_trade(
        self,
        order_id: str,
        symbol: str,
        trade: dict[str, Any],
        plan: dict[str, Any],
        policy: dict[str, Any],
        benchmark_vwap: Optional[float] = None,
    ) -> DisciplineScore:
        """
        评估单笔交易。

        Args:
            order_id: 订单 ID
            symbol: 标的代码
            trade: 实际交易信息
            plan: 交易计划
            policy: 风险政策
            benchmark_vwap: 基准 VWAP（可选）

        Returns:
            DisciplineScore: 纪律评分
        """
        # 1. 计算分项评分
        plan_adherence_score = self.calculate_plan_adherence_score(trade, plan)
        execution_quality_score = self.calculate_execution_quality_score(
            trade, benchmark_vwap
        )
        risk_respect_score = self.calculate_risk_respect_score(trade, policy)

        # 2. 计算综合评分
        overall_score, overall_rating = self.calculate_overall_score(
            plan_adherence_score,
            execution_quality_score,
            risk_respect_score,
        )

        # 3. 获取违规记录
        rule_violations = trade.get("rule_violations", [])

        # 4. 获取情绪标签
        emotion_tag = trade.get("emotion_tag")

        # 5. 创建纪律评分
        score = DisciplineScore(
            order_id=order_id,
            symbol=symbol,
            trade_date=trade.get("trade_date", datetime.now(timezone.utc)),
            plan_adherence_score=plan_adherence_score,
            execution_quality_score=execution_quality_score,
            risk_respect_score=risk_respect_score,
            overall_score=overall_score,
            overall_rating=overall_rating,
            rule_violations=rule_violations,
            violation_count=len(rule_violations),
            emotion_tag=emotion_tag,
        )

        # 6. 添加到历史记录
        self._score_history.append(score)

        return score

    def generate_discipline_report(
        self,
        order_id: str,
        include_breakdown: bool = True,
    ) -> dict[str, Any]:
        """
        生成纪律评分报告。

        Args:
            order_id: 订单 ID
            include_breakdown: 是否包含明细

        Returns:
            dict: 纪律评分报告
        """
        # 查找对应订单的评分
        score = next((s for s in self._score_history if s.order_id == order_id), None)

        if not score:
            return {"error": f"未找到订单 {order_id} 的纪律评分"}

        report = {
            "order_id": order_id,
            "symbol": score.symbol,
            "trade_date": score.trade_date.isoformat(),
            "overall_assessment": {
                "overall_score": score.overall_score,
                "overall_rating": score.overall_rating,
            },
            "scored_at": score.scored_at.isoformat(),
        }

        if include_breakdown:
            report["score_breakdown"] = {
                "plan_adherence": {
                    "score": score.plan_adherence_score,
                    "weight": score.plan_adherence_weight,
                },
                "execution_quality": {
                    "score": score.execution_quality_score,
                    "weight": score.execution_quality_weight,
                },
                "risk_respect": {
                    "score": score.risk_respect_score,
                    "weight": score.risk_respect_weight,
                },
            }
            report["violations"] = {
                "count": score.violation_count,
                "details": score.rule_violations,
            }
            if score.emotion_tag:
                report["emotion_tag"] = score.emotion_tag

        return report

    def get_score_history(self, limit: int = 100) -> list[DisciplineScore]:
        """获取评分历史。"""
        return self._score_history[-limit:]

    def clear_history(self) -> None:
        """清空评分历史。"""
        self._score_history.clear()
