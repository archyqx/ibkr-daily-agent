"""Scheduler 真实进程 - 生产级定时任务服务。"""

from __future__ import annotations

import logging
import signal
import sys
import time
from datetime import datetime, timezone
from typing import Optional

from libs.scheduler.task_executor import (
    ScheduledTaskExecutor,
    get_executor,
    run_daily_analysis,
    run_rebalance_check,
    run_auto_invest,
    run_post_trade_scan,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


class SchedulerService:
    """Scheduler 服务进程。"""

    def __init__(self):
        self.executor: Optional[ScheduledTaskExecutor] = None
        self._running = False
        self._setup_signal_handlers()

    def _setup_signal_handlers(self) -> None:
        """设置信号处理器。"""
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)

    def _signal_handler(self, signum, frame) -> None:
        """信号处理。"""
        logger.info(f"收到信号 {signum}，准备关闭服务...")
        self._running = False

    def initialize(self) -> None:
        """初始化服务。"""
        logger.info("初始化 Scheduler 服务...")

        # 获取执行器
        self.executor = get_executor()

        # 注册定时任务
        self._register_jobs()

        logger.info("Scheduler 服务初始化完成")

    def _register_jobs(self) -> None:
        """注册定时任务。"""
        if not self.executor:
            raise RuntimeError("Executor 未初始化")

        # 1. 每日分析 (每个交易日 9:00)
        self.executor.add_cron_job(
            func=run_daily_analysis,
            cron_expression="0 9 * * 1-5",  # 周一至周五 9:00
            job_id="daily_analysis",
            name="每日 AI 分析",
        )
        logger.info("已注册：每日 AI 分析 (0 9 * * 1-5)")

        # 2. 调仓检查 (每周一 9:30)
        self.executor.add_cron_job(
            func=run_rebalance_check,
            cron_expression="0 9 30 * * 1",  # 每周一 9:30
            job_id="rebalance_check",
            name="调仓检查",
        )
        logger.info("已注册：调仓检查 (0 9 30 * * 1)")

        # 3. 自动定投 (每天 10:00)
        self.executor.add_cron_job(
            func=run_auto_invest,
            cron_expression="0 10 * * *",  # 每天 10:00
            job_id="auto_invest",
            name="自动定投",
        )
        logger.info("已注册：自动定投 (0 10 * * *)")

        # 4. Post-Trade 扫描 (每 6 小时)
        self.executor.add_cron_job(
            func=run_post_trade_scan,
            cron_expression="0 */6 * * *",  # 每 6 小时
            job_id="post_trade_scan",
            name="Post-Trade 扫描",
        )
        logger.info("已注册：Post-Trade 扫描 (0 */6 * * *)")

    def start(self) -> None:
        """启动服务。"""
        if not self.executor:
            raise RuntimeError("Executor 未初始化")

        logger.info("启动 Scheduler 服务...")
        self.executor.start()
        self._running = True

        logger.info("Scheduler 服务已启动")
        logger.info("按 Ctrl+C 停止服务")

        # 主循环
        try:
            while self._running:
                time.sleep(60)

                # 定期健康检查
                self._health_check()

        except KeyboardInterrupt:
            logger.info("收到中断信号")
        finally:
            self.stop()

    def _health_check(self) -> None:
        """健康检查。"""
        # 检查执行器状态
        if not self.executor.scheduler.running:
            logger.warning("Scheduler 已停止运行")

        # 列出当前任务
        jobs = self.executor.list_jobs()
        logger.debug(f"当前任务数：{len(jobs)}")

    def stop(self) -> None:
        """停止服务。"""
        logger.info("停止 Scheduler 服务...")

        if self.executor:
            self.executor.shutdown(wait=True)

        self._running = False
        logger.info("Scheduler 服务已停止")


def main():
    """主函数。"""
    logger.info("=" * 60)
    logger.info("Scheduler 服务启动")
    logger.info("=" * 60)

    service = SchedulerService()

    try:
        service.initialize()
        service.start()
    except Exception as e:
        logger.exception(f"服务启动失败：{e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
