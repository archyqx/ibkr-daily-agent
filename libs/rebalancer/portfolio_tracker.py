"""组合追踪器 - 维护组合峰值和历史回撤。"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import List, Optional
from uuid import uuid4


@dataclass
class NAVRecord:
    """净值记录。"""

    record_id: str = field(default_factory=lambda: str(uuid4()))
    nav: float = 0.0  # 当前净值
    peak_nav: float = 0.0  # 历史峰值净值
    drawdown: float = 0.0  # 当前回撤（0~1）
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict:
        """转换为字典。"""
        return {
            "record_id": self.record_id,
            "nav": self.nav,
            "peak_nav": self.peak_nav,
            "drawdown": self.drawdown,
            "timestamp": self.timestamp.isoformat(),
        }


class PortfolioTracker:
    """组合追踪器 - 维护组合峰值和历史回撤（支持数据库持久化）。"""
    
    def __init__(self, initial_nav: float = 0.0, account_id: Optional[str] = None, use_db: bool = False):
        """初始化组合追踪器。
        
        Args:
            initial_nav: 初始净值
            account_id: 账户 ID（用于持久化）
            use_db: 是否启用数据库持久化
        """
        self.peak_nav: float = initial_nav
        self.current_nav: float = initial_nav
        self.nav_history: List[NAVRecord] = []
        self.max_drawdown: float = 0.0
        self.account_id: Optional[str] = account_id
        self.use_db: bool = use_db
        
        # 从数据库加载最新记录（如果启用）
        if use_db and account_id:
            self._load_from_db()
        elif initial_nav > 0:
            self._add_record(initial_nav)

    def update(
        self, current_nav: float, timestamp: Optional[datetime] = None
    ) -> NAVRecord:
        """更新组合净值并计算回撤。

        Args:
            current_nav: 当前净值
            timestamp: 时间戳（默认当前时间）

        Returns:
            NAVRecord: 更新后的净值记录
        """
        if current_nav <= 0:
            raise ValueError("净值必须为正数")

        ts = timestamp or datetime.now(timezone.utc)

        # 更新当前净值
        self.current_nav = current_nav

        # 更新峰值（只增不减）
        if current_nav > self.peak_nav:
            self.peak_nav = current_nav

        # 计算当前回撤（0~1 体系）
        drawdown = (
            (self.peak_nav - current_nav) / self.peak_nav if self.peak_nav > 0 else 0.0
        )

        # 更新历史最大回撤
        if drawdown > self.max_drawdown:
            self.max_drawdown = drawdown

        # 添加记录
        record = NAVRecord(
            nav=current_nav,
            peak_nav=self.peak_nav,
            drawdown=drawdown,
            timestamp=ts,
        )
        self.nav_history.append(record)

        return record

    def get_current_drawdown(self) -> float:
        """获取当前回撤（0~1 体系）。"""
        if self.peak_nav == 0:
            return 0.0
        return (self.peak_nav - self.current_nav) / self.peak_nav

    def get_max_drawdown(self, days: Optional[int] = None) -> float:
        """获取指定时间段内的最大回撤。

        Args:
            days: 天数（None 表示所有历史）

        Returns:
            float: 最大回撤（0~1 体系）
        """
        if not self.nav_history:
            return 0.0

        if days is None:
            return self.max_drawdown

        # 过滤指定天数的记录
        from datetime import timedelta

        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        recent_records = [r for r in self.nav_history if r.timestamp >= cutoff]

        if not recent_records:
            return 0.0

        # 返回最大回撤
        return max(r.drawdown for r in recent_records)

    def get_days_in_drawdown(self, threshold: float = 0.0) -> int:
        """获取处于回撤状态的天数。

        Args:
            threshold: 回撤阈值（0~1 体系）

        Returns:
            int: 天数
        """
        if not self.nav_history:
            return 0

        count = sum(1 for r in self.nav_history if r.drawdown >= threshold)
        return count

    def get_recovery_progress(self) -> float:
        """获取恢复进度（0~1 体系）。

        Returns:
            float: 恢复进度（1.0 表示完全恢复）
        """
        if self.peak_nav == 0:
            return 1.0

        if self.current_nav >= self.peak_nav:
            return 1.0

        # 计算从最大回撤到当前的恢复比例
        if self.max_drawdown == 0:
            return 1.0

        current_dd = self.get_current_drawdown()
        return 1.0 - (current_dd / self.max_drawdown) if self.max_drawdown > 0 else 1.0

    def _add_record(self, nav: float) -> None:
        """添加净值记录（并持久化到数据库，如果启用）。"""
        record = NAVRecord(
            nav=nav,
            peak_nav=self.peak_nav,
            drawdown=self.get_current_drawdown(),
        )
        self.nav_history.append(record)
        
        # 持久化到数据库
        if self.use_db and self.account_id:
            self._persist_to_db(record)
    
    def _persist_to_db(self, record: NAVRecord) -> None:
        """持久化记录到数据库。"""
        try:
            from libs.db import repo as db_repo
            
            db_repo.insert_nav_record(
                account_id=self.account_id,
                nav=record.nav,
                peak_nav=record.peak_nav,
                drawdown=record.drawdown,
                timestamp=record.timestamp,
            )
        except Exception as e:
            # 数据库失败不影响内存操作
            import logging
            logger = logging.getLogger(__name__)
            logger.warning(f"Failed to persist NAV record: {e}")
    
    def _load_from_db(self) -> None:
        """从数据库加载最新记录。"""
        try:
            from libs.db import repo as db_repo
            
            latest = db_repo.get_latest_nav_record(self.account_id)
            if latest:
                self.current_nav = latest["nav"]
                self.peak_nav = latest["peak_nav"]
                self.max_drawdown = latest["drawdown"]
                
                # 加载历史记录
                history = db_repo.get_nav_history(self.account_id, days=90)
                self.nav_history = [
                    NAVRecord(
                        nav=r["nav"],
                        peak_nav=r["peak_nav"],
                        drawdown=r["drawdown"],
                        timestamp=r["timestamp"],
                    )
                    for r in history
                ]
        except Exception as e:
            import logging
            logger = logging.getLogger(__name__)
            logger.warning(f"Failed to load from database: {e}")
            # 回退到初始值
            self.current_nav = 0.0
            self.peak_nav = 0.0
            self.max_drawdown = 0.0

    def get_statistics(self) -> dict:
        """获取统计信息。

        Returns:
            dict: 统计信息
        """
        return {
            "current_nav": self.current_nav,
            "peak_nav": self.peak_nav,
            "current_drawdown": self.get_current_drawdown(),
            "max_drawdown": self.max_drawdown,
            "days_in_drawdown": self.get_days_in_drawdown(0.0),
            "days_in_significant_drawdown": self.get_days_in_drawdown(
                0.1
            ),  # >10% 回撤天数
            "recovery_progress": self.get_recovery_progress(),
            "total_records": len(self.nav_history),
        }

    def clear_history(self, keep_days: int = 365) -> int:
        """清理历史记录，保留指定天数的数据。

        Args:
            keep_days: 保留的天数

        Returns:
            int: 删除的记录数
        """
        from datetime import timedelta

        cutoff = datetime.now(timezone.utc) - timedelta(days=keep_days)

        original_count = len(self.nav_history)
        self.nav_history = [r for r in self.nav_history if r.timestamp >= cutoff]

        deleted_count = original_count - len(self.nav_history)
        return deleted_count
