"""调仓引擎 - 生产级实现。"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from enum import Enum
from typing import Any, Literal, Optional
from uuid import UUID, uuid4

from libs.broker.ibkr_adapter import IBKRAdapter, IBKROrderError, IBKRValidationError
from libs.db import repo as db_repo
from libs.schemas.broker import PositionSnapshot

logger = logging.getLogger(__name__)


class RebalanceFrequency(str, Enum):
    """调仓频率。"""

    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"


class RebalanceStatus(str, Enum):
    """调仓状态。"""

    PENDING = "pending"
    CALCULATING = "calculating"
    EXECUTING = "executing"
    COMPLETED = "completed"
    PARTIALLY_COMPLETED = "partially_completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class TargetWeight:
    """目标权重。"""

    symbol: str
    target_pct: float  # 目标占比 (0-100)
    current_pct: float  # 当前占比 (0-100)
    deviation: float  # 偏差 (target - current)
    target_value: float  # 目标市值
    current_value: float  # 当前市值
    trade_value: float  # 需要交易的市值 (>0 买入，<0 卖出)
    trade_shares: int  # 需要交易的股数


@dataclass
class RebalancePlan:
    """调仓计划。"""

    plan_id: UUID = field(default_factory=uuid4)
    account_id: str = ""
    frequency: RebalanceFrequency = RebalanceFrequency.WEEKLY
    target_date: date = field(default_factory=date.today)
    status: RebalanceStatus = RebalanceStatus.PENDING

    # 调仓标的
    targets: list[TargetWeight] = field(default_factory=list)

    # 执行结果
    executed_trades: list[dict] = field(default_factory=list)
    failed_trades: list[dict] = field(default_factory=list)

    # 统计信息
    total_trades: int = 0
    successful_trades: int = 0
    failed_trades_count: int = 0
    total_turnover: float = 0.0  # 总成交额

    # 时间戳
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


@dataclass
class RebalanceConfig:
    """调仓配置。"""

    rebalance_threshold: float = 0.05  # 调仓阈值（偏差超过此值才调仓，0~1 体系）
    max_single_trade_usd: float = 100000.0  # 单笔交易上限
    min_single_trade_usd: float = 100.0  # 单笔交易下限
    cash_buffer: float = 0.02  # 现金缓冲（保留一定比例现金，0~1 体系）
    order_type: Literal["MKT", "LMT"] = "MKT"  # 订单类型
    time_in_force: Literal["DAY", "GTC"] = "DAY"  # 订单有效期
    dry_run: bool = False  # 干跑模式


class RebalanceEngine:
    """调仓引擎。"""

    def __init__(
        self,
        ibkr_adapter: Optional[IBKRAdapter] = None,
        config: Optional[RebalanceConfig] = None,
        use_db: bool = True,
    ):
        self.ibkr = ibkr_adapter
        self.config = config or RebalanceConfig()
        self._use_db = use_db
        self._current_plan: Optional[RebalancePlan] = None

    def calculate_target_weights(
        self,
        portfolio: list[PositionSnapshot],
        nav: float,
        target_weights: dict[str, float],  # symbol -> target_pct
    ) -> list[TargetWeight]:
        """
        计算目标权重。

        Args:
            portfolio: 当前持仓
            nav: 净资产
            target_weights: 目标权重配置

        Returns:
            list[TargetWeight]: 调仓目标列表
        """
        targets = []

        # 计算当前持仓市值
        current_positions = {pos.symbol: pos.market_value or 0.0 for pos in portfolio}

        # 计算所有标的（包括目标中但当前未持有的）
        all_symbols = set(current_positions.keys()) | set(target_weights.keys())

        for symbol in all_symbols:
            current_value = current_positions.get(symbol, 0.0)
            current_pct = (current_value / nav * 100) if nav > 0 else 0.0

            target_pct = target_weights.get(symbol, 0.0)
            deviation = target_pct - current_pct

            # 计算目标市值和交易市值
            target_value = (target_pct / 100.0) * nav
            trade_value = target_value - current_value

            # 计算交易股数
            current_price = self._get_current_price(symbol)
            trade_shares = 0
            if current_price > 0:
                shares_decimal = Decimal(str(abs(trade_value))) / Decimal(
                    str(current_price)
                )
                trade_shares = int(
                    shares_decimal.to_integral_value(rounding=ROUND_HALF_UP)
                )

            targets.append(
                TargetWeight(
                    symbol=symbol,
                    target_pct=target_pct,
                    current_pct=current_pct,
                    deviation=deviation,
                    target_value=target_value,
                    current_value=current_value,
                    trade_value=trade_value,
                    trade_shares=trade_shares if trade_value > 0 else -trade_shares,
                )
            )

        return targets

    def calculate_deviation(
        self,
        current_weights: dict[str, float],
        target_weights: dict[str, float],
    ) -> dict[str, float]:
        """
        计算偏差。

        Returns:
            dict[symbol, deviation_pct]: 偏差百分比
        """
        all_symbols = set(current_weights.keys()) | set(target_weights.keys())
        deviations = {}

        for symbol in all_symbols:
            current = current_weights.get(symbol, 0.0)
            target = target_weights.get(symbol, 0.0)
            deviations[symbol] = target - current

        return deviations

    def generate_rebalance_trades(
        self,
        targets: list[TargetWeight],
        nav: float,
    ) -> list[TargetWeight]:
        """
        生成调仓交易。

        过滤条件：
        - 偏差超过阈值
        - 交易金额在限制范围内
        - 考虑现金缓冲
        """
        trades = []

        for target in targets:
            # 过滤 1: 偏差超过阈值（0~1 体系）
            if abs(target.deviation) < self.config.rebalance_threshold:
                logger.debug(
                    f"跳过 {target.symbol}: 偏差 {target.deviation * 100:.2f}% < 阈值 {self.config.rebalance_threshold * 100}%"
                )
                continue

            # 过滤 2: 交易金额限制
            trade_usd = abs(target.trade_value)
            if trade_usd < self.config.min_single_trade_usd:
                logger.debug(
                    f"跳过 {target.symbol}: 交易金额 ${trade_usd:.2f} < 最小 ${self.config.min_single_trade_usd:.2f}"
                )
                continue

            if trade_usd > self.config.max_single_trade_usd:
                logger.warning(
                    f"限制 {target.symbol}: 交易金额 ${trade_usd:.2f} > 最大 ${self.config.max_single_trade_usd:.2f}，将调整"
                )
                # 调整交易金额到上限
                adjustment_ratio = self.config.max_single_trade_usd / trade_usd
                target = TargetWeight(
                    symbol=target.symbol,
                    target_pct=target.target_pct,
                    current_pct=target.current_pct,
                    deviation=target.deviation * adjustment_ratio,
                    target_value=target.target_value,
                    current_value=target.current_value,
                    trade_value=target.trade_value * adjustment_ratio,
                    trade_shares=int(target.trade_shares * adjustment_ratio),
                )

            trades.append(target)

        # 按偏差绝对值排序，优先调偏差大的
        trades.sort(key=lambda t: abs(t.deviation), reverse=True)

        logger.info(f"生成 {len(trades)} 笔调仓交易")
        return trades

    def execute_rebalance(self, plan: RebalancePlan) -> RebalancePlan:
        """
        执行调仓。

        Args:
            plan: 调仓计划

        Returns:
            RebalancePlan: 执行后的调仓计划
        """
        logger.info(f"开始执行调仓计划：{plan.plan_id}")

        plan.status = RebalanceStatus.EXECUTING
        plan.started_at = datetime.now(timezone.utc)

        if not self.ibkr:
            plan.status = RebalanceStatus.FAILED
            plan.failed_trades.append(
                {
                    "error": "IBKR 适配器未初始化",
                }
            )
            return plan

        for target in plan.targets:
            if target.trade_shares == 0:
                continue

            # 执行交易
            trade_result = self._execute_trade(target)

            if trade_result["success"]:
                plan.executed_trades.append(trade_result)
                plan.successful_trades += 1
                plan.total_turnover += trade_result.get("filled_amount", 0.0)
            else:
                plan.failed_trades.append(trade_result)
                plan.failed_trades_count += 1

            plan.total_trades += 1

        # 更新状态
        if plan.failed_trades_count == 0:
            plan.status = RebalanceStatus.COMPLETED
        elif plan.successful_trades > 0:
            plan.status = RebalanceStatus.PARTIALLY_COMPLETED
        else:
            plan.status = RebalanceStatus.FAILED

        plan.completed_at = datetime.now(timezone.utc)

        # 持久化
        if self._use_db:
            self._persist_plan(plan)

        logger.info(
            f"调仓计划执行完成：{plan.plan_id} - "
            f"成功={plan.successful_trades}/{plan.total_trades}, "
            f"成交额=${plan.total_turnover:.2f}"
        )

        self._current_plan = plan
        return plan

    def _execute_trade(self, target: TargetWeight) -> dict[str, Any]:
        """执行单笔交易。"""
        try:
            # 确定买卖方向
            side = "buy" if target.trade_value > 0 else "sell"
            quantity = abs(target.trade_shares)

            if quantity <= 0:
                return {
                    "success": False,
                    "symbol": target.symbol,
                    "error": "交易股数无效",
                }

            # 干跑模式
            if self.config.dry_run:
                logger.info(
                    f"[DRY RUN] {side.upper()} {quantity} {target.symbol} "
                    f"@ ${self._get_current_price(target.symbol):.2f}"
                )
                return {
                    "success": True,
                    "symbol": target.symbol,
                    "side": side,
                    "quantity": quantity,
                    "dry_run": True,
                }

            # 实际下单
            if not self.ibkr:
                return {
                    "success": False,
                    "symbol": target.symbol,
                    "error": "IBKR 适配器未初始化",
                }

            order_id = self.ibkr.place_order(
                symbol=target.symbol,
                side=side,
                quantity=quantity,
                order_type=self.config.order_type,
                tif=self.config.time_in_force,
            )

            logger.info(
                f"调仓订单已提交：{order_id} - {side} {quantity} {target.symbol}"
            )

            return {
                "success": True,
                "symbol": target.symbol,
                "side": side,
                "quantity": quantity,
                "order_id": order_id,
            }

        except IBKRValidationError as e:
            logger.error(f"订单验证失败 {target.symbol}: {e}")
            return {
                "success": False,
                "symbol": target.symbol,
                "error": f"订单验证失败：{str(e)}",
            }

        except IBKROrderError as e:
            logger.error(f"订单错误 {target.symbol}: {e}")
            return {
                "success": False,
                "symbol": target.symbol,
                "error": f"订单错误：{str(e)}",
            }

        except Exception as e:
            logger.exception(f"执行交易失败 {target.symbol}: {e}")
            return {
                "success": False,
                "symbol": target.symbol,
                "error": f"执行失败：{str(e)}",
            }

    def _get_current_price(self, symbol: str) -> float:
        """获取当前价格。"""
        try:
            from libs.data_services_domain.openbb_adapter import OpenBBAdapter

            adapter = OpenBBAdapter()
            from datetime import timedelta

            prices = adapter.get_historical_price(
                symbol,
                start_date=(datetime.now().date() - timedelta(days=1)).strftime(
                    "%Y-%m-%d"
                ),
            )

            if prices and len(prices) > 0:
                return float(prices[-1].get("close", 0))

            return 0.0

        except Exception as e:
            logger.error(f"获取价格失败 {symbol}: {e}")
            return 0.0

    def _persist_plan(self, plan: RebalancePlan) -> None:
        """持久化调仓计划。"""
        # TODO: 实现数据库持久化
        pass

    def get_current_plan(self) -> Optional[RebalancePlan]:
        """获取当前调仓计划。"""
        return self._current_plan

    def create_rebalance_plan(
        self,
        account_id: str,
        portfolio: list[PositionSnapshot],
        nav: float,
        target_weights: dict[str, float],
        frequency: RebalanceFrequency = RebalanceFrequency.WEEKLY,
    ) -> RebalancePlan:
        """创建调仓计划。"""
        plan = RebalancePlan(
            account_id=account_id,
            frequency=frequency,
            target_date=date.today(),
        )

        # 计算目标权重
        targets = self.calculate_target_weights(portfolio, nav, target_weights)

        # 生成调仓交易
        trades = self.generate_rebalance_trades(targets, nav)

        plan.targets = trades
        plan.status = RebalanceStatus.PENDING

        logger.info(
            f"创建调仓计划：{plan.plan_id} - "
            f"标的数={len(trades)}, "
            f"频率={frequency.value}"
        )

        return plan
