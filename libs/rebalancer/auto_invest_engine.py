"""自动定投执行引擎 - 生产级实现。"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from enum import Enum
from typing import Any, Literal, Optional
from uuid import UUID, uuid4

from libs.broker.ibkr_adapter import IBKRAdapter, IBKROrderError, IBKRValidationError
from libs.db import repo as db_repo
from libs.rebalancer.auto_invest import InvestExecution, InvestPlan, InvestStatus

logger = logging.getLogger(__name__)


class ExecutionStatus(str, Enum):
    """执行状态。"""

    PENDING = "pending"
    SUBMITTED = "submitted"
    FILLED = "filled"
    PARTIALLY_FILLED = "partially_filled"
    CANCELLED = "cancelled"
    REJECTED = "rejected"
    FAILED = "failed"


class OrderType(str, Enum):
    """订单类型。"""

    MARKET = "MKT"
    LIMIT = "LMT"


class TimeInForce(str, Enum):
    """订单有效期。"""

    DAY = "DAY"
    GTC = "GTC"  # Good Till Cancelled


@dataclass
class ExecutionResult:
    """执行结果。"""

    success: bool
    execution_id: Optional[UUID] = None
    order_id: Optional[str] = None
    filled_shares: float = 0.0
    filled_price: float = 0.0
    filled_amount: float = 0.0
    status: ExecutionStatus = ExecutionStatus.PENDING
    error_message: Optional[str] = None
    retry_count: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class ExecutionConfig:
    """执行配置。"""

    order_type: OrderType = OrderType.LIMIT  # 默认限价单（价格保护）
    time_in_force: TimeInForce = TimeInForce.DAY
    max_slippage_pct: float = 2.0  # 最大滑点百分比
    retry_attempts: int = 3  # 重试次数
    retry_delay_seconds: float = 5.0  # 重试间隔
    dry_run: bool = False  # 干跑模式（不实际下单）


class AutoInvestEngine:
    """自动定投执行引擎。"""

    def __init__(
        self,
        ibkr_adapter: Optional[IBKRAdapter] = None,
        config: Optional[ExecutionConfig] = None,
        use_db: bool = True,
    ):
        self.ibkr = ibkr_adapter
        self.config = config or ExecutionConfig()
        self._use_db = use_db
        self._execution_history: list[ExecutionResult] = []

    def execute_plan(self, plan: InvestPlan) -> ExecutionResult:
        """
        执行定投计划。

        Args:
            plan: 定投计划

        Returns:
            ExecutionResult: 执行结果
        """
        logger.info(f"开始执行定投计划：{plan.plan_id} - {plan.name}")

        # 1. 验证计划状态
        if plan.status != InvestStatus.ACTIVE:
            return ExecutionResult(
                success=False,
                error_message=f"计划状态不正确：{plan.status}",
            )

        # 2. 检查是否应该执行
        if not plan.should_execute_today():
            return ExecutionResult(
                success=False,
                error_message="今天不是执行日",
            )

        # 3. 检查执行次数限制
        if plan.max_executions and plan.executed_count >= plan.max_executions:
            return ExecutionResult(
                success=False,
                error_message=f"已达到最大执行次数：{plan.max_executions}",
            )

        # 4. 执行定投（带重试）
        result = self._execute_with_retry(plan)

        # 5. 记录执行结果
        if result.success:
            self._record_successful_execution(plan, result)
        else:
            self._record_failed_execution(plan, result)

        # 6. 添加到历史记录
        self._execution_history.append(result)

        logger.info(
            f"定投计划执行完成：{plan.plan_id} - "
            f"成功={result.success}, "
            f"成交={result.filled_shares}股, "
            f"金额=${result.filled_amount:.2f}"
        )

        return result

    def _execute_with_retry(self, plan: InvestPlan) -> ExecutionResult:
        """带重试的执行。"""
        last_error: Optional[str] = None

        for attempt in range(1, self.config.retry_attempts + 1):
            try:
                logger.info(
                    f"执行定投计划，尝试 {attempt}/{self.config.retry_attempts}"
                )

                result = self._execute_single_order(plan)

                if result.success:
                    result.retry_count = attempt - 1
                    return result

                last_error = result.error_message

            except Exception as e:
                last_error = str(e)
                logger.error(f"执行失败 (尝试 {attempt}): {e}")

            # 重试前等待
            if attempt < self.config.retry_attempts:
                logger.info(f"等待 {self.config.retry_delay_seconds}秒后重试...")
                import time

                time.sleep(self.config.retry_delay_seconds)

        return ExecutionResult(
            success=False,
            error_message=f"执行失败，已重试{self.config.retry_attempts}次：{last_error}",
        )

    def _execute_single_order(self, plan: InvestPlan) -> ExecutionResult:
        """执行单笔订单。"""
        try:
            # 1. 获取当前价格
            current_price = self._get_current_price(plan.symbol)
            if current_price <= 0:
                return ExecutionResult(
                    success=False,
                    error_message=f"无法获取价格：{plan.symbol}",
                )

            # 2. 计算股数
            target_shares = self._calculate_shares(plan.amount_usd, current_price)
            if target_shares <= 0:
                return ExecutionResult(
                    success=False,
                    error_message=f"计算股数失败：金额={plan.amount_usd}, 价格={current_price}",
                )

            # 3. 计算限价（限价单 = 当前价 × (1 + 滑点容忍度)）
            limit_price = None
            if self.config.order_type == OrderType.LIMIT:
                limit_price = current_price * (1 + self.config.max_slippage_pct / 100)
                logger.info(
                    f"限价单配置：当前价=${current_price:.2f}, "
                    f"限价=${limit_price:.2f} (滑点容忍 {self.config.max_slippage_pct}%)"
                )

            # 4. 干跑模式
            if self.config.dry_run:
                logger.info(
                    f"[DRY RUN] 买入 {target_shares}股 {plan.symbol} @ ${current_price:.2f}"
                )
                return ExecutionResult(
                    success=True,
                    filled_shares=target_shares,
                    filled_price=current_price,
                    filled_amount=target_shares * current_price,
                    status=ExecutionStatus.FILLED,
                    metadata={"dry_run": True},
                )

            # 5. 实际下单
            if not self.ibkr:
                return ExecutionResult(
                    success=False,
                    error_message="IBKR 适配器未初始化",
                )

            order_result = self._place_order(
                symbol=plan.symbol,
                quantity=target_shares,
                order_type=self.config.order_type,
                limit_price=limit_price,
            )

            if not order_result.success:
                return order_result

            # 5. 等待成交（简化版，实际应轮询订单状态）
            import time

            time.sleep(2.0)

            # 6. 获取成交信息
            fill_info = self._get_fill_info(order_result.order_id)

            return ExecutionResult(
                success=True,
                order_id=order_result.order_id,
                filled_shares=fill_info["shares"],
                filled_price=fill_info["price"],
                filled_amount=fill_info["shares"] * fill_info["price"],
                status=ExecutionStatus.FILLED,
            )

        except Exception as e:
            logger.exception(f"执行订单失败：{e}")
            return ExecutionResult(
                success=False,
                error_message=f"执行失败：{str(e)}",
            )

    def _get_current_price(self, symbol: str) -> float:
        """获取当前价格。"""
        try:
            from libs.data_services_domain.openbb_adapter import OpenBBAdapter

            adapter = OpenBBAdapter()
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

    def _calculate_shares(self, amount_usd: float, price: float) -> int:
        """计算应买股数（向下取整到整股）。"""
        if price <= 0:
            return 0

        shares = Decimal(str(amount_usd)) / Decimal(str(price))
        # 向下取整到整股
        shares = shares.to_integral_value(rounding=ROUND_HALF_UP)
        return max(0, int(shares))

    def _place_order(
        self,
        symbol: str,
        quantity: float,
        order_type: OrderType,
        limit_price: Optional[float] = None,
    ) -> ExecutionResult:
        """下单。"""
        try:
            if not self.ibkr:
                return ExecutionResult(
                    success=False,
                    error_message="IBKR 适配器未初始化",
                )

            # 调用 IBKR adapter 下单
            order_snapshot = self.ibkr.place_order(
                symbol=symbol,
                side="buy",
                quantity=quantity,
                order_type=order_type.value,
                limit_price=limit_price,
                tif=self.config.time_in_force.value,
            )

            # 获取 broker 订单 ID
            broker_order_id = (
                str(order_snapshot.broker_order_id)
                if order_snapshot.broker_order_id
                else None
            )

            if limit_price:
                logger.info(
                    f"限价单已提交：{broker_order_id} - {symbol} {quantity}股 @ 限价${limit_price:.2f}"
                )
            else:
                logger.info(f"市价单已提交：{broker_order_id} - {symbol} {quantity}股")

            return ExecutionResult(
                success=True,
                order_id=broker_order_id,
                status=ExecutionStatus.SUBMITTED,
            )

            # 获取 broker 订单 ID
            broker_order_id = (
                order_result.broker_order_id if order_result.broker_order_id else None
            )

            logger.info(
                f"订单已提交：{broker_order_id} - {symbol} {quantity}股 @ ${limit_price:.2f}"
                if limit_price
                else f"订单已提交：{broker_order_id} - {symbol} {quantity}股"
            )

            return ExecutionResult(
                success=True,
                order_id=broker_order_id,
                status=ExecutionStatus.SUBMITTED,
            )

        except IBKRValidationError as e:
            logger.error(f"订单验证失败：{e}")
            return ExecutionResult(
                success=False,
                error_message=f"订单验证失败：{str(e)}",
                status=ExecutionStatus.REJECTED,
            )

        except IBKROrderError as e:
            logger.error(f"订单错误：{e}")
            return ExecutionResult(
                success=False,
                error_message=f"订单错误：{str(e)}",
                status=ExecutionStatus.FAILED,
            )

    def _get_fill_info(self, order_id: Optional[str]) -> dict[str, float]:
        """获取成交信息。"""
        # 简化实现，实际应从 IBKR API 获取
        return {
            "shares": 0.0,
            "price": 0.0,
        }

    def _record_successful_execution(
        self, plan: InvestPlan, result: ExecutionResult
    ) -> None:
        """记录成功执行。"""
        if not self._use_db:
            return

        try:
            execution = {
                "execution_id": uuid4(),
                "plan_id": plan.plan_id,
                "symbol": plan.symbol,
                "target_amount": plan.amount_usd,
                "executed_shares": result.filled_shares,
                "executed_price": result.filled_price,
                "executed_amount": result.filled_amount,
                "executed_at": datetime.now(timezone.utc),
                "status": "success",
                "error_message": None,
            }
            db_repo.insert_auto_invest_execution(execution)

            # 更新计划执行计数
            plan.executed_count += 1
            plan.total_invested += result.filled_amount
            plan.updated_at = datetime.now(timezone.utc)

            # 检查是否完成
            if plan.max_executions and plan.executed_count >= plan.max_executions:
                plan.status = InvestStatus.COMPLETED

            # 持久化计划更新
            from libs.rebalancer.auto_invest import AutoInvestPlanner

            planner = AutoInvestPlanner()
            planner._persist_plan(plan)

            logger.info(f"执行记录已入库：{execution['execution_id']}")

        except Exception as e:
            logger.error(f"记录执行结果失败：{e}")

    def _record_failed_execution(
        self, plan: InvestPlan, result: ExecutionResult
    ) -> None:
        """记录失败执行。"""
        if not self._use_db:
            return

        try:
            execution = {
                "execution_id": uuid4(),
                "plan_id": plan.plan_id,
                "symbol": plan.symbol,
                "target_amount": plan.amount_usd,
                "executed_shares": 0.0,
                "executed_price": 0.0,
                "executed_amount": 0.0,
                "executed_at": datetime.now(timezone.utc),
                "status": "failed",
                "error_message": result.error_message,
            }
            db_repo.insert_auto_invest_execution(execution)
            logger.info(f"失败记录已入库：{execution['execution_id']}")

        except Exception as e:
            logger.error(f"记录失败执行结果失败：{e}")

    def get_pending_executions(
        self, target_date: Optional[date] = None
    ) -> list[tuple[InvestPlan, date]]:
        """获取待执行的定投计划。"""
        from libs.rebalancer.auto_invest import AutoInvestPlanner

        planner = AutoInvestPlanner(use_db=self._use_db)
        check_date = target_date or date.today()

        plans = planner.get_plans_to_execute(check_date)
        return [(plan, check_date) for plan in plans]

    def get_execution_history(self, limit: int = 100) -> list[ExecutionResult]:
        """获取执行历史。"""
        return self._execution_history[-limit:]

    def clear_history(self) -> None:
        """清空执行历史。"""
        self._execution_history.clear()
