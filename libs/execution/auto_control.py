"""自动操作控制模块。"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum
from pathlib import Path

import yaml


class TradeType(str, Enum):
    LONG_BUY = "long_term_buy"
    LONG_SELL = "long_term_sell"
    LONG_REBALANCE = "long_term_rebalance"
    SHORT_BUY = "short_term_buy"
    SHORT_SELL = "short_term_sell"
    SHORT_REBALANCE = "short_term_rebalance"


@dataclass
class TradeLimits:
    """交易限额。"""

    daily_trade_limit: int = 10
    single_trade_max_usd: float = 50000.0
    daily_volume_max_usd: float = 200000.0


@dataclass
class AutoTradingConfig:
    """自动交易配置。"""

    enabled: bool = True
    confirmation_required: bool = False
    toggles: dict[str, bool] = field(
        default_factory=lambda: {
            "long_term_buy": True,
            "long_term_sell": True,
            "long_term_rebalance": True,
            "short_term_buy": True,
            "short_term_sell": True,
            "short_term_rebalance": False,
        }
    )
    limits: TradeLimits = field(default_factory=TradeLimits)

    @classmethod
    def from_yaml(cls, path: str = "configs/account_dna.yaml") -> "AutoTradingConfig":
        """从 YAML 文件加载配置。"""
        config_path = Path(path)
        if not config_path.exists():
            return cls()

        with open(config_path, "r", encoding="utf-8") as file:
            data = yaml.safe_load(file) or {}

        auto_config = data.get("auto_trading", {})
        limits = auto_config.get("limits", {})

        return cls(
            enabled=auto_config.get("enabled", True),
            confirmation_required=auto_config.get("confirmation_required", False),
            toggles=auto_config.get("toggles", cls().toggles),
            limits=TradeLimits(
                daily_trade_limit=limits.get("daily_trade_limit", 10),
                single_trade_max_usd=limits.get("single_trade_max_usd", 50000.0),
                daily_volume_max_usd=limits.get("daily_volume_max_usd", 200000.0),
            ),
        )

    def is_enabled(self, trade_type: TradeType) -> bool:
        """检查特定交易类型是否启用。"""
        if not self.enabled:
            return False
        return self.toggles.get(trade_type.value, False)


class AutoTradingController:
    """自动交易控制器。"""

    def __init__(self, config: AutoTradingConfig | None = None):
        self.config = config or AutoTradingConfig.from_yaml()
        self._daily_trade_count: int = 0
        self._daily_volume: float = 0.0
        self._last_reset: date = date.today()

    def _reset_if_new_day(self) -> None:
        """如果是新的一天，重置计数器。"""
        today = date.today()
        if self._last_reset != today:
            self._daily_trade_count = 0
            self._daily_volume = 0.0
            self._last_reset = today

    def can_execute(self, trade_type: TradeType, amount_usd: float) -> tuple[bool, str]:
        """检查是否可以执行交易。"""
        self._reset_if_new_day()

        if not self.config.enabled:
            return False, "自动交易已禁用"

        if not self.config.is_enabled(trade_type):
            return False, f"{trade_type.value} 已禁用"

        if (
            amount_usd > self.config.limits.single_trade_max_usd
            and self.config.confirmation_required
        ):
            return False, f"单笔金额 ${amount_usd:.2f} 超过限额，需要确认"

        if self._daily_trade_count >= self.config.limits.daily_trade_limit:
            return False, "已达到每日交易次数限制"

        if self._daily_volume + amount_usd > self.config.limits.daily_volume_max_usd:
            return False, "已达到每日交易量限制"

        return True, "允许执行"

    def record_trade(self, amount_usd: float) -> None:
        """记录已执行的交易。"""
        self._reset_if_new_day()
        self._daily_trade_count += 1
        self._daily_volume += amount_usd

    def get_status(self) -> dict[str, object]:
        """获取当前状态。"""
        self._reset_if_new_day()
        return {
            "enabled": self.config.enabled,
            "daily_trade_count": self._daily_trade_count,
            "daily_trade_limit": self.config.limits.daily_trade_limit,
            "daily_volume": self._daily_volume,
            "daily_volume_limit": self.config.limits.daily_volume_max_usd,
            "toggles": self.config.toggles,
        }
