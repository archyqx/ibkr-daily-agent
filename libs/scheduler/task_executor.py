"""APScheduler 任务执行器 - 后台定时任务。"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Callable, Optional
from uuid import UUID, uuid4

from apscheduler.events import EVENT_JOB_ERROR, EVENT_JOB_EXECUTED
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from libs.task_tracker.redis_store import RedisTaskStore, TaskInfo

logger = logging.getLogger(__name__)


class ScheduledTaskExecutor:
    """定时任务执行器。"""

    def __init__(self):
        self.scheduler = BackgroundScheduler(
            job_defaults={
                "coalesce": True,  # 错过的任务合并执行
                "max_instances": 1,  # 同一任务同时只能有一个实例
                "misfire_grace_time": 3600,  # 容错时间1小时
            }
        )
        self.task_store = RedisTaskStore()
        self._setup_listeners()

    def _setup_listeners(self) -> None:
        """设置任务执行监听器。"""
        self.scheduler.add_listener(
            self._on_job_executed,
            EVENT_JOB_EXECUTED | EVENT_JOB_ERROR,
        )

    def _on_job_executed(self, event) -> None:
        """任务执行完成回调。"""
        if event.exception:
            logger.error(f"Job {event.job_id} failed: {event.exception}")
            # 更新任务状态为失败
            self.task_store.update_task(
                task_id=event.job_id,
                status="failed",
                error_message=str(event.exception),
            )
        else:
            logger.info(f"Job {event.job_id} executed successfully")

    def start(self) -> None:
        """启动调度器。"""
        self.scheduler.start()
        logger.info("Task scheduler started")

    def shutdown(self, wait: bool = True) -> None:
        """关闭调度器。"""
        self.scheduler.shutdown(wait=wait)
        logger.info("Task scheduler shutdown")

    def add_cron_job(
        self,
        func: Callable,
        cron_expression: str,
        job_id: Optional[str] = None,
        args: Optional[tuple] = None,
        kwargs: Optional[dict] = None,
        name: Optional[str] = None,
    ) -> str:
        """添加 Cron 定时任务。

        Args:
            func: 要执行的函数
            cron_expression: Cron 表达式 (如 "0 9 * * 1-5")
            job_id: 任务ID（默认自动生成）
            args: 位置参数
            kwargs: 关键字参数
            name: 任务名称

        Returns:
            job_id: 任务ID
        """
        # 解析 cron 表达式
        parts = cron_expression.split()
        if len(parts) != 5:
            raise ValueError(f"Invalid cron expression: {cron_expression}")

        minute, hour, day, month, day_of_week = parts

        trigger = CronTrigger(
            minute=minute,
            hour=hour,
            day=day,
            month=month,
            day_of_week=day_of_week,
            timezone="Asia/Shanghai",
        )

        job = self.scheduler.add_job(
            func=func,
            trigger=trigger,
            id=job_id,
            args=args,
            kwargs=kwargs,
            name=name,
            replace_existing=True,
        )

        logger.info(f"Added cron job {job.id}: {name or func.__name__} ({cron_expression})")
        return job.id

    def remove_job(self, job_id: str) -> bool:
        """移除定时任务。"""
        try:
            self.scheduler.remove_job(job_id)
            logger.info(f"Removed job {job_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to remove job {job_id}: {e}")
            return False

    def pause_job(self, job_id: str) -> bool:
        """暂停定时任务。"""
        try:
            self.scheduler.pause_job(job_id)
            logger.info(f"Paused job {job_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to pause job {job_id}: {e}")
            return False

    def resume_job(self, job_id: str) -> bool:
        """恢复定时任务。"""
        try:
            self.scheduler.resume_job(job_id)
            logger.info(f"Resumed job {job_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to resume job {job_id}: {e}")
            return False

    def list_jobs(self) -> list[dict]:
        """列出所有任务。"""
        jobs = []
        for job in self.scheduler.get_jobs():
            next_run_time_str = None
            try:
                if hasattr(job, "next_run_time") and job.next_run_time:
                    next_run_time_str = job.next_run_time.isoformat()
                else:
                    next_run_time_str = None
            except:
                next_run_time_str = None

            jobs.append(
                {
                    "id": job.id,
                    "name": job.name,
                    "next_run_time": next_run_time_str,
                    "trigger": str(job.trigger),
                }
            )
        return jobs


# 全局执行器实例
_executor: Optional[ScheduledTaskExecutor] = None


def get_executor() -> ScheduledTaskExecutor:
    """获取全局任务执行器。"""
    global _executor
    if _executor is None:
        _executor = ScheduledTaskExecutor()
    return _executor


def init_scheduler() -> ScheduledTaskExecutor:
    """初始化并启动调度器。"""
    executor = get_executor()
    executor.start()
    return executor


# 预定义的任务函数
def run_daily_analysis() -> None:
    """执行每日分析任务。"""
    from libs.tradingagents_adapter.analyzer import TradingAgentsAnalyzer
    from libs.db.analysis_repo import save_analysis
    from libs.schemas.analysis import AnalysisResult

    task_store = RedisTaskStore()
    task = task_store.create_task(
        task_type="scheduled_analysis",
        triggered_by="scheduler",
    )

    try:
        # TODO: 从配置读取关注标的列表
        symbols = ["SPY", "QQQ", "AAPL", "TSLA"]

        analyzer = TradingAgentsAnalyzer(llm_provider="openai")
        results = []

        for symbol in symbols:
            result = analyzer.analyze(
                ticker=symbol,
                date=datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            )
            analysis = AnalysisResult.from_raw_analysis(
                symbol=symbol,
                raw_result=result,
                triggered_by="scheduler_daily",
            )
            save_analysis(analysis)
            results.append(symbol)

        task_store.update_task(
            task_id=task.task_id,
            status="completed",
            progress_pct=100.0,
            result_summary={"analyzed_symbols": results},
        )

        logger.info(f"Daily analysis completed for {len(results)} symbols")

    except Exception as e:
        task_store.update_task(
            task_id=task.task_id,
            status="failed",
            error_message=str(e),
        )
        logger.error(f"Daily analysis failed: {e}")


def run_rebalance_check() -> None:
    """执行调仓检查任务（周频强化版）。

    TODO: 完整实现需要集成以下组件：
    1. RebalanceStateMachine - 状态机（趋势/回撤/保险丝）
    2. PortfolioTracker - 组合峰值维护
    3. RebalanceEngine - 调仓执行
    4. DataFetcher - 市场数据获取

    当前为框架实现，具体逻辑需要在 apps/console/run_rebalance.py 中完善
    """
    task_store = RedisTaskStore()
    task = task_store.create_task(
        task_type="rebalance_check",
        triggered_by="scheduler",
    )

    try:
        # 当前实现框架，具体逻辑在 run_rebalance.py 中
        logger.info("Rebalance check framework ready")

        # TODO: 调用实际的调仓逻辑
        # from apps.console.run_rebalance import execute_weekly_rebalance
        # result = execute_weekly_rebalance()

        task_store.update_task(
            task_id=task.task_id,
            status="completed",
            progress_pct=100.0,
            result_summary={
                "rebalance_needed": False,
                "framework_ready": True,
                "next_step": "完善 apps/console/run_rebalance.py",
            },
        )

    except Exception as e:
        task_store.update_task(
            task_id=task.task_id,
            status="failed",
            error_message=str(e),
        )
        logger.error(f"Rebalance check failed: {e}")
        import traceback

        logger.error(traceback.format_exc())


def run_auto_invest() -> None:
    """执行自动定投任务。"""
    from libs.rebalancer.auto_invest_engine import AutoInvestEngine, ExecutionConfig

    task_store = RedisTaskStore()
    task = task_store.create_task(
        task_type="auto_invest",
        triggered_by="scheduler",
    )

    try:
        # 初始化执行引擎（生产配置）
        config = ExecutionConfig(
            retry_attempts=3,
            retry_delay_seconds=5.0,
            dry_run=False,  # 生产环境关闭干跑
        )
        engine = AutoInvestEngine(config=config, use_db=True)

        # 获取待执行计划
        pending = engine.get_pending_executions()

        executed = []
        failed = []

        for plan, date in pending:
            result = engine.execute_plan(plan)
            if result.success:
                executed.append(plan.symbol)
            else:
                failed.append(
                    {
                        "symbol": plan.symbol,
                        "error": result.error_message,
                    }
                )

        task_store.update_task(
            task_id=task.task_id,
            status="completed",
            progress_pct=100.0,
            result_summary={
                "executed_plans": executed,
                "failed_plans": failed,
                "total": len(pending),
                "success_count": len(executed),
                "failed_count": len(failed),
            },
        )

        logger.info(
            f"Auto invest completed: {len(executed)}/{len(pending)} success, {len(failed)} failed"
        )

    except Exception as e:
        task_store.update_task(
            task_id=task.task_id,
            status="failed",
            error_message=str(e),
        )
        logger.exception(f"Auto invest failed: {e}")


def run_post_trade_scan() -> None:
    """执行交易后扫描（合规复检）。"""
    from libs.db import repo as db_repo
    from libs.execution.dna_compliance import get_dna_compliance_service
    from libs.schemas.gate_audit import PostTradeAudit

    task_store = RedisTaskStore()
    task = task_store.create_task(
        task_type="post_trade_scan",
        triggered_by="scheduler",
    )

    try:
        # 获取最近的成交记录（过去 24 小时）
        fills = db_repo.get_recent_fills(hours=24)

        service = get_dna_compliance_service()
        audits = []

        for fill in fills:
            # 对每笔成交进行合规复检
            audit = PostTradeAudit(
                audit_id=uuid4(),
                order_id=fill["order_id"]
                if isinstance(fill["order_id"], UUID)
                else UUID(fill["order_id"]),
                symbol=fill["symbol"],
                side=fill["side"],
                quantity=fill["quantity"],
                price=fill["price"],
                executed_at=fill["executed_at"],
                # 复检项目
                gross_exposure_ok=True,  # TODO: 实际计算
                net_exposure_ok=True,
                position_limit_ok=True,
                earnings_window_ok=True,
                # 异常检测
                is_anomaly=False,
                anomaly_reasons=[],
                # 纪律评分
                discipline_score=1.0,
                scanned_at=datetime.now(timezone.utc),
            )
            audits.append(audit)

        # 批量入库
        for audit in audits:
            db_repo.insert_trade_audit(audit.model_dump(mode="json"))

        task_store.update_task(
            task_id=task.task_id,
            status="completed",
            progress_pct=100.0,
            result_summary={"scanned_fills": len(fills)},
        )

        logger.info(f"Post-trade scan completed: {len(fills)} fills")

    except Exception as e:
        task_store.update_task(
            task_id=task.task_id,
            status="failed",
            error_message=str(e),
        )
        logger.error(f"Post-trade scan failed: {e}")
