"""自动定投计划模块。

支持定期定额投资（DCA）策略，按固定频率投入固定金额到指定标的。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
import calendar
from enum import Enum
from typing import Literal, cast
from uuid import UUID, uuid4
import logging

from libs.db import repo as db_repo

logger = logging.getLogger(__name__)


class InvestFrequency(str, Enum):
    """定投频率。"""

    DAILY = "daily"
    WEEKLY = "weekly"
    BIWEEKLY = "biweekly"
    MONTHLY = "monthly"


class InvestStatus(str, Enum):
    """定投计划状态。"""

    ACTIVE = "active"
    PAUSED = "paused"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


@dataclass
class InvestPlan:
    """定投计划定义。"""

    plan_id: UUID
    name: str
    symbol: str
    amount_usd: float
    frequency: InvestFrequency
    start_date: date
    end_date: date | None
    status: InvestStatus
    created_at: datetime
    updated_at: datetime
    max_executions: int | None = None
    executed_count: int = 0
    total_invested: float = 0.0

    def should_execute_today(self, today: date | None = None) -> bool:
        """检查今天是否应该执行定投。"""
        if self.status != InvestStatus.ACTIVE:
            return False

        check_date = today or date.today()

        if check_date < self.start_date:
            return False

        if self.end_date and check_date > self.end_date:
            return False

        if self.max_executions and self.executed_count >= self.max_executions:
            return False

        days_since_start = (check_date - self.start_date).days

        if self.frequency == InvestFrequency.DAILY:
            return True
        elif self.frequency == InvestFrequency.WEEKLY:
            return days_since_start % 7 == 0
        elif self.frequency == InvestFrequency.BIWEEKLY:
            return days_since_start % 14 == 0
        elif self.frequency == InvestFrequency.MONTHLY:
            return check_date.day == self.start_date.day

        return False

    def get_next_execution_date(self, from_date: date | None = None) -> date | None:
        """计算下一次执行日期。"""
        if self.status != InvestStatus.ACTIVE:
            return None

        base_date = from_date or date.today()

        if base_date < self.start_date:
            return self.start_date

        if self.frequency == InvestFrequency.DAILY:
            next_date = base_date + timedelta(days=1)
        elif self.frequency == InvestFrequency.WEEKLY:
            days_until_next = 7 - ((base_date - self.start_date).days % 7)
            next_date = base_date + timedelta(days=days_until_next)
        elif self.frequency == InvestFrequency.BIWEEKLY:
            days_until_next = 14 - ((base_date - self.start_date).days % 14)
            next_date = base_date + timedelta(days=days_until_next)
        elif self.frequency == InvestFrequency.MONTHLY:
            target_day = self.start_date.day
            if base_date.day < target_day:
                last_day = calendar.monthrange(base_date.year, base_date.month)[1]
                next_date = base_date.replace(day=min(target_day, last_day))
            else:
                if base_date.month == 12:
                    next_year, next_month = base_date.year + 1, 1
                else:
                    next_year, next_month = base_date.year, base_date.month + 1
                last_day = calendar.monthrange(next_year, next_month)[1]
                next_date = date(next_year, next_month, min(target_day, last_day))
        else:
            return None

        if self.end_date and next_date > self.end_date:
            return None

        if self.max_executions and self.executed_count >= self.max_executions:
            return None

        return next_date


@dataclass
class InvestExecution:
    """定投执行记录。"""

    execution_id: UUID
    plan_id: UUID
    symbol: str
    target_amount: float
    executed_shares: float
    executed_price: float
    executed_amount: float
    executed_at: datetime
    status: Literal["success", "failed", "pending"]
    error_message: str | None = None


class AutoInvestPlanner:
    """定投计划管理器。"""

    def __init__(self, use_db: bool = True) -> None:
        self._plans: dict[UUID, InvestPlan] = {}
        self._db_enabled: bool = use_db
        if self._db_enabled:
            self._load_from_db()

    def _load_from_db(self) -> None:
        try:
            rows = db_repo.list_auto_invest_plans(limit=1000)
        except Exception:
            self._db_enabled = False
            return

        for row in rows:
            plan = InvestPlan(
                plan_id=cast(UUID, row["plan_id"]),
                name=cast(str, row["name"]),
                symbol=cast(str, row["symbol"]),
                amount_usd=float(cast(int | float | str, row["amount_usd"])),
                frequency=InvestFrequency(str(row["frequency"])),
                start_date=cast(date, row["start_date"]),
                end_date=cast(date | None, row["end_date"]),
                status=InvestStatus(str(row["status"])),
                created_at=cast(datetime, row["created_at"]),
                updated_at=cast(datetime, row["updated_at"]),
                max_executions=cast(int | None, row["max_executions"]),
                executed_count=int(cast(int | float | str, row["executed_count"])),
                total_invested=float(cast(int | float | str, row["total_invested"])),
            )
            self._plans[plan.plan_id] = plan

    def _persist_plan(self, plan: InvestPlan) -> None:
        if not self._db_enabled:
            return
        try:
            db_repo.upsert_auto_invest_plan(
                {
                    "plan_id": plan.plan_id,
                    "name": plan.name,
                    "symbol": plan.symbol,
                    "amount_usd": plan.amount_usd,
                    "frequency": plan.frequency.value,
                    "start_date": plan.start_date,
                    "end_date": plan.end_date,
                    "status": plan.status.value,
                    "created_at": plan.created_at,
                    "updated_at": plan.updated_at,
                    "max_executions": plan.max_executions,
                    "executed_count": plan.executed_count,
                    "total_invested": plan.total_invested,
                }
            )
        except Exception:
            self._db_enabled = False

    def create_plan(
        self,
        name: str,
        symbol: str,
        amount_usd: float,
        frequency: InvestFrequency,
        start_date: date,
        end_date: date | None = None,
        max_executions: int | None = None,
    ) -> InvestPlan:
        """创建新的定投计划。"""
        if amount_usd <= 0:
            raise ValueError("定投金额必须大于 0")

        if end_date and end_date < start_date:
            raise ValueError("结束日期不能早于开始日期")

        now = datetime.now(timezone.utc)
        plan = InvestPlan(
            plan_id=uuid4(),
            name=name,
            symbol=symbol,
            amount_usd=amount_usd,
            frequency=frequency,
            start_date=start_date,
            end_date=end_date,
            status=InvestStatus.ACTIVE,
            created_at=now,
            updated_at=now,
            max_executions=max_executions,
        )
        self._plans[plan.plan_id] = plan
        self._persist_plan(plan)
        return plan

    def get_plan(self, plan_id: UUID) -> InvestPlan | None:
        """获取定投计划。"""
        return self._plans.get(plan_id)

    def list_plans(
        self,
        status: InvestStatus | None = None,
        symbol: str | None = None,
    ) -> list[InvestPlan]:
        """列出定投计划。"""
        plans = list(self._plans.values())

        if status:
            plans = [p for p in plans if p.status == status]

        if symbol:
            plans = [p for p in plans if p.symbol == symbol]

        return sorted(plans, key=lambda p: p.created_at, reverse=True)

    def pause_plan(self, plan_id: UUID) -> InvestPlan | None:
        """暂停定投计划。"""
        plan = self._plans.get(plan_id)
        if plan and plan.status == InvestStatus.ACTIVE:
            plan.status = InvestStatus.PAUSED
            plan.updated_at = datetime.now(timezone.utc)
            self._persist_plan(plan)
        return plan

    def resume_plan(self, plan_id: UUID) -> InvestPlan | None:
        """恢复定投计划。"""
        plan = self._plans.get(plan_id)
        if plan and plan.status == InvestStatus.PAUSED:
            plan.status = InvestStatus.ACTIVE
            plan.updated_at = datetime.now(timezone.utc)
            self._persist_plan(plan)
        return plan

    def cancel_plan(self, plan_id: UUID) -> InvestPlan | None:
        """取消定投计划。"""
        plan = self._plans.get(plan_id)
        if plan:
            plan.status = InvestStatus.CANCELLED
            plan.updated_at = datetime.now(timezone.utc)
            self._persist_plan(plan)
        return plan

    def complete_plan(self, plan_id: UUID) -> InvestPlan | None:
        """标记定投计划为完成。"""
        plan = self._plans.get(plan_id)
        if plan:
            plan.status = InvestStatus.COMPLETED
            plan.updated_at = datetime.now(timezone.utc)
            self._persist_plan(plan)
        return plan

    def delete_plan(self, plan_id: UUID, force: bool = False) -> bool:
        """删除定投计划。

        Args:
            plan_id: 计划 ID
            force: 是否强制删除（跳过运行中检查）

        Returns:
            bool: 是否删除成功

        Raises:
            ValueError: 如果计划正在运行中且未强制删除
        """
        plan = self._plans.get(plan_id)
        if not plan:
            return False

        # 检查是否是运行中的计划
        if plan.status == InvestStatus.ACTIVE and not force:
            raise ValueError(
                f"计划 '{plan.name}' 正在运行中，删除将导致未执行订单被取消。"
                f"如需强制删除，请使用 force=True 参数。"
            )

        # 取消未执行的订单（如果计划正在运行中）
        if plan.status == InvestStatus.ACTIVE:
            try:
                from libs.broker.ibkr_adapter import IBKRAdapter
                from libs.settings import get_settings
                
                settings = get_settings()
                ibkr = IBKRAdapter(
                    host=settings.ibkr_gateway_host,
                    port=settings.ibkr_gateway_port_auto,
                    client_id=settings.ibkr_client_id,
                )
                
                # 连接 IBKR
                ibkr.connect()
                
                # 获取所有挂单
                open_orders = ibkr.fetch_open_orders()
                
                # 取消与此计划相关的挂单（通过标的匹配）
                cancelled_count = 0
                for order in open_orders:
                    if order.symbol == plan.symbol:
                        try:
                            # 将 UUID 转换为字符串
                            order_id_str = str(order.order_id) if not isinstance(order.order_id, str) else order.order_id
                            ibkr.cancel_order(order_id_str)
                            cancelled_count += 1
                            logger.info(
                                f"Cancelled order {order.order_id} for plan {plan.name}"
                            )
                        except Exception as cancel_error:
                            logger.warning(
                                f"Failed to cancel order {order.order_id}: {cancel_error}"
                            )
                
                # 断开连接
                ibkr.disconnect()
                
                if cancelled_count > 0:
                    logger.info(
                        f"Cancelled {cancelled_count} open orders for plan {plan.name}"
                    )
                    
            except ImportError:
                logger.warning(
                    "IBKR adapter not available, skipping order cancellation"
                )
            except Exception as e:
                logger.warning(f"Failed to cancel open orders: {e}")

        # 从内存中删除
        del self._plans[plan_id]

        # 从数据库软删除（如果启用）
        if self._db_enabled:
            try:
                db_repo.soft_delete_invest_plan(plan_id)
                logger.info(f"Plan {plan_id} soft-deleted from database")
            except Exception as e:
                logger.warning(f"Database soft-delete failed: {e}")

        return True

    def record_execution(
        self,
        plan_id: UUID,
        executed_shares: float,
        executed_price: float,
        status: Literal["success", "failed", "pending"] = "success",
        error_message: str | None = None,
    ) -> InvestExecution | None:
        """记录一次定投执行。"""
        plan = self._plans.get(plan_id)
        if not plan:
            return None

        executed_amount = executed_shares * executed_price

        execution = InvestExecution(
            execution_id=uuid4(),
            plan_id=plan_id,
            symbol=plan.symbol,
            target_amount=plan.amount_usd,
            executed_shares=executed_shares,
            executed_price=executed_price,
            executed_amount=executed_amount,
            executed_at=datetime.now(timezone.utc),
            status=status,
            error_message=error_message,
        )

        if status == "success":
            plan.executed_count += 1
            plan.total_invested += executed_amount
            plan.updated_at = datetime.now(timezone.utc)

            if plan.max_executions and plan.executed_count >= plan.max_executions:
                plan.status = InvestStatus.COMPLETED

            self._persist_plan(plan)

        if self._db_enabled:
            try:
                db_repo.insert_auto_invest_execution(
                    {
                        "execution_id": execution.execution_id,
                        "plan_id": execution.plan_id,
                        "symbol": execution.symbol,
                        "target_amount": execution.target_amount,
                        "executed_shares": execution.executed_shares,
                        "executed_price": execution.executed_price,
                        "executed_amount": execution.executed_amount,
                        "executed_at": execution.executed_at,
                        "status": execution.status,
                        "error_message": execution.error_message,
                    }
                )
            except Exception:
                self._db_enabled = False

        return execution

    def get_plans_to_execute(self, today: date | None = None) -> list[InvestPlan]:
        """获取今天需要执行的定投计划。"""
        check_date = today or date.today()
        return [
            plan
            for plan in self._plans.values()
            if plan.should_execute_today(check_date)
        ]
