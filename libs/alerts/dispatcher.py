from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import cast
from uuid import uuid4

from libs.db import repo as db_repo


class AlertLevel(str, Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


@dataclass
class AlertEvent:
    level: AlertLevel
    title: str
    message: str
    created_at: datetime


@dataclass
class AlertChannels:
    in_app: bool = True
    email_enabled: bool = False
    webhook_enabled: bool = False


class AlertDispatcher:
    def __init__(self, channels: AlertChannels | None = None) -> None:
        self._events: list[AlertEvent] = []
        self._channels = channels or AlertChannels()
        self._db_enabled: bool = True
        self._load_recent_events()

    def _load_recent_events(self) -> None:
        try:
            rows = db_repo.list_alert_events(limit=100)
        except Exception:
            self._db_enabled = False
            return

        self._events = [
            AlertEvent(
                level=AlertLevel(str(row["level"])),
                title=str(row["title"]),
                message=str(row["message"]),
                created_at=cast(datetime, row["created_at"]),
            )
            for row in reversed(rows)
        ]

    def send(self, level: AlertLevel, title: str, message: str) -> AlertEvent:
        event = AlertEvent(
            level=level,
            title=title,
            message=message,
            created_at=datetime.now(timezone.utc),
        )
        self._events.append(event)
        if self._db_enabled:
            try:
                db_repo.insert_alert_event(
                    {
                        "alert_id": uuid4(),
                        "level": event.level.value,
                        "title": event.title,
                        "message": event.message,
                        "channel_in_app": self._channels.in_app,
                        "channel_email": self._channels.email_enabled,
                        "channel_webhook": self._channels.webhook_enabled,
                        "created_at": event.created_at,
                    }
                )
            except Exception:
                self._db_enabled = False
        return event

    def send_trade_alert(
        self, amount_usd: float, threshold_usd: float
    ) -> AlertEvent | None:
        if amount_usd < threshold_usd:
            return None
        return self.send(
            AlertLevel.WARNING,
            "大额交易告警",
            f"检测到大额交易：${amount_usd:,.2f}（阈值 ${threshold_usd:,.2f}）",
        )

    def send_loss_alert(
        self, daily_loss_pct: float, threshold_pct: float
    ) -> AlertEvent | None:
        if daily_loss_pct < threshold_pct:
            return None
        return self.send(
            AlertLevel.CRITICAL,
            "单日亏损告警",
            f"检测到单日亏损 {daily_loss_pct:.2f}%（阈值 {threshold_pct:.2f}%）",
        )

    def send_risk_reject_alert(self, reason: str) -> AlertEvent:
        return self.send(AlertLevel.CRITICAL, "风控拒绝告警", f"风控拒绝交易：{reason}")

    def list_events(self) -> list[AlertEvent]:
        return list(self._events)

    def channel_status(self) -> dict[str, bool]:
        return {
            "in_app": self._channels.in_app,
            "email": self._channels.email_enabled,
            "webhook": self._channels.webhook_enabled,
        }

    def set_channels(self, channels: AlertChannels) -> None:
        self._channels = channels
