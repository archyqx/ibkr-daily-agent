from __future__ import annotations

import json
import pickle
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any, Optional
from uuid import UUID, uuid4

try:
    import redis

    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False

from libs.settings import get_settings


@dataclass
class TaskInfo:
    """任务信息。"""

    task_id: str
    task_type: str  # analysis, auto_trade, rebalance, invest
    status: str  # pending, running, completed, failed, cancelled

    # 任务参数
    symbol: Optional[str] = None
    account_type: Optional[str] = None
    account_id: Optional[str] = None

    # 运行时信息
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    progress_pct: float = 0.0

    # 结果摘要
    result_summary: Optional[dict] = None
    error_message: Optional[str] = None

    # 审计
    triggered_by: str = "system"  # user/system/manual
    llm_providers_used: list[str] = None

    def __post_init__(self):
        if self.llm_providers_used is None:
            self.llm_providers_used = []


class RedisTaskStore:
    """Redis 任务存储。"""

    KEY_PREFIX = "ibkr:task:"
    ACTIVE_TASKS_KEY = "ibkr:active_tasks"
    TASK_HISTORY_KEY = "ibkr:task_history"

    def __init__(self):
        self._redis: Optional[redis.Redis] = None
        self._connect()

    def _connect(self) -> None:
        """连接 Redis。"""
        if not REDIS_AVAILABLE:
            return

        try:
            settings = get_settings()
            self._redis = redis.Redis(
                host=settings.redis_host,
                port=settings.redis_port,
                db=0,
                decode_responses=True,
                socket_connect_timeout=5,
                socket_timeout=5,
            )
            self._redis.ping()
        except Exception:
            self._redis = None

    @contextmanager
    def _connection(self):
        """上下文管理器确保连接可用。"""
        if not self.is_available:
            yield None
            return

        try:
            self._redis.ping()
        except Exception:
            self._connect()

        yield self._redis

    @property
    def is_available(self) -> bool:
        """检查 Redis 是否可用。"""
        if not REDIS_AVAILABLE or self._redis is None:
            return False
        try:
            self._redis.ping()
            return True
        except Exception:
            return False

    def create_task(
        self,
        task_type: str,
        symbol: Optional[str] = None,
        account_type: Optional[str] = None,
        account_id: Optional[str] = None,
        triggered_by: str = "system",
    ) -> TaskInfo:
        """创建新任务。"""
        task_id = str(uuid4())
        task = TaskInfo(
            task_id=task_id,
            task_type=task_type,
            status="pending",
            symbol=symbol,
            account_type=account_type,
            account_id=account_id,
            started_at=datetime.now(timezone.utc).isoformat(),
            triggered_by=triggered_by,
        )

        with self._connection() as r:
            if r:
                key = f"{self.KEY_PREFIX}{task_id}"
                r.setex(key, 86400, json.dumps(asdict(task)))  # 24小时过期
                r.sadd(self.ACTIVE_TASKS_KEY, task_id)

        return task

    def update_task(
        self,
        task_id: str,
        status: Optional[str] = None,
        progress_pct: Optional[float] = None,
        result_summary: Optional[dict] = None,
        error_message: Optional[str] = None,
        llm_providers_used: Optional[list[str]] = None,
    ) -> Optional[TaskInfo]:
        """更新任务状态。"""
        task = self.get_task(task_id)
        if not task:
            return None

        if status:
            task.status = status
            if status in ("completed", "failed", "cancelled"):
                task.completed_at = datetime.now(timezone.utc).isoformat()

        if progress_pct is not None:
            task.progress_pct = progress_pct

        if result_summary:
            task.result_summary = result_summary

        if error_message:
            task.error_message = error_message

        if llm_providers_used:
            task.llm_providers_used = llm_providers_used

        with self._connection() as r:
            if r:
                key = f"{self.KEY_PREFIX}{task_id}"
                r.setex(key, 86400, json.dumps(asdict(task)))

                # 如果任务完成，从活跃集合移除并加入历史
                if status in ("completed", "failed", "cancelled"):
                    r.srem(self.ACTIVE_TASKS_KEY, task_id)
                    r.lpush(self.TASK_HISTORY_KEY, json.dumps(asdict(task)))
                    r.ltrim(self.TASK_HISTORY_KEY, 0, 999)  # 保留最近1000条

        return task

    def get_task(self, task_id: str) -> Optional[TaskInfo]:
        """获取单个任务。"""
        with self._connection() as r:
            if not r:
                return None

            key = f"{self.KEY_PREFIX}{task_id}"
            data = r.get(key)
            if data:
                return TaskInfo(**json.loads(data))
            return None

    def get_active_tasks(self) -> list[TaskInfo]:
        """获取所有活跃任务。"""
        with self._connection() as r:
            if not r:
                return []

            task_ids = r.smembers(self.ACTIVE_TASKS_KEY)
            tasks = []
            for tid in task_ids:
                task = self.get_task(tid)
                if task:
                    tasks.append(task)
            return sorted(tasks, key=lambda t: t.started_at or "", reverse=True)

    def get_task_history(self, limit: int = 100) -> list[TaskInfo]:
        """获取任务历史。"""
        with self._connection() as r:
            if not r:
                return []

            history = r.lrange(self.TASK_HISTORY_KEY, 0, limit - 1)
            tasks = [TaskInfo(**json.loads(h)) for h in history]
            return tasks

    def cancel_task(self, task_id: str) -> bool:
        """取消任务。"""
        task = self.get_task(task_id)
        if not task or task.status not in ("pending", "running"):
            return False

        self.update_task(task_id, status="cancelled")
        return True

    def cleanup_expired(self) -> int:
        """清理过期任务，返回清理数量。"""
        with self._connection() as r:
            if not r:
                return 0

            # 扫描过期键
            count = 0
            for key in r.scan_iter(match=f"{self.KEY_PREFIX}*"):
                if not r.ttl(key):  # 已过期
                    task_id = key.decode().replace(self.KEY_PREFIX, "")
                    r.srem(self.ACTIVE_TASKS_KEY, task_id)
                    count += 1

            return count
