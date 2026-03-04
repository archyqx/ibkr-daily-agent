from __future__ import annotations

import fnmatch
import re
from dataclasses import dataclass
from typing import Literal, Optional

import yaml
from pydantic import BaseModel, Field


class AccountTypeRule(BaseModel):
    """账户类型映射规则。"""

    name: str
    account_id_pattern: str  # 支持通配符如 "*LT*", "ST-*"
    account_type: Literal["long_term", "short_term", "unknown"]
    priority: int = 0  # 优先级，数字越大越优先
    description: Optional[str] = None


class AccountTypeViewConfig(BaseModel):
    """账户视图配置。"""

    display_name: str
    account_type: Literal["long_term", "short_term", "aggregated"]
    allowed_sides: list[str] = Field(
        default_factory=lambda: ["buy", "sell", "rebalance"]
    )
    rebalance_frequency: Literal["daily", "weekly", "monthly"] = "weekly"
    max_beta: float = 1.0
    show_in_overview: bool = True
    position_filters: dict = Field(default_factory=dict)  # 额外过滤条件


class AccountTypeMappingConfig(BaseModel):
    """账户类型映射总配置。"""

    rules: list[AccountTypeRule] = Field(default_factory=list)
    views: dict[str, AccountTypeViewConfig] = Field(default_factory=dict)
    default_view: str = "aggregated"


@dataclass
class ResolvedAccountType:
    """解析后的账户类型信息。"""

    account_id: str
    account_type: Literal["long_term", "short_term", "unknown"]
    matched_rule: Optional[str] = None
    view_config: Optional[AccountTypeViewConfig] = None


class AccountTypeMapper:
    """账户类型映射器。"""

    def __init__(self, config_path: str = "configs/account_dna.yaml"):
        self.config_path = config_path
        self._config: Optional[AccountTypeMappingConfig] = None
        self._load_config()

    def _load_config(self) -> None:
        """从配置文件加载映射规则。"""
        try:
            with open(self.config_path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
            mapping_data = data.get("account_type_mapping", {})
            self._config = AccountTypeMappingConfig.model_validate(mapping_data)
        except Exception:
            # 使用默认配置
            self._config = AccountTypeMappingConfig(
                rules=[
                    AccountTypeRule(
                        name="长线账户规则",
                        account_id_pattern="*LT*",
                        account_type="long_term",
                        priority=10,
                    ),
                    AccountTypeRule(
                        name="短线账户规则",
                        account_id_pattern="*ST*",
                        account_type="short_term",
                        priority=10,
                    ),
                ],
                views={
                    "aggregated": AccountTypeViewConfig(
                        display_name="总账户视图",
                        account_type="aggregated",
                        allowed_sides=["buy", "sell", "rebalance"],
                        rebalance_frequency="weekly",
                        max_beta=1.0,
                    ),
                    "long_term": AccountTypeViewConfig(
                        display_name="长线账户",
                        account_type="long_term",
                        allowed_sides=["buy", "sell", "rebalance"],
                        rebalance_frequency="weekly",
                        max_beta=0.8,
                    ),
                    "short_term": AccountTypeViewConfig(
                        display_name="短线账户",
                        account_type="short_term",
                        allowed_sides=["buy", "sell"],  # 短线不调仓
                        rebalance_frequency="daily",
                        max_beta=1.5,
                    ),
                },
            )

    def resolve_account_type(self, account_id: str) -> ResolvedAccountType:
        """根据账户ID解析账户类型。"""
        if not self._config:
            return ResolvedAccountType(
                account_id=account_id,
                account_type="unknown",
            )

        # 按优先级排序规则
        sorted_rules = sorted(
            self._config.rules,
            key=lambda r: r.priority,
            reverse=True,
        )

        for rule in sorted_rules:
            if self._match_pattern(account_id, rule.account_id_pattern):
                view_config = self._config.views.get(rule.account_type)
                return ResolvedAccountType(
                    account_id=account_id,
                    account_type=rule.account_type,
                    matched_rule=rule.name,
                    view_config=view_config,
                )

        # 无匹配规则
        return ResolvedAccountType(
            account_id=account_id,
            account_type="unknown",
            view_config=self._config.views.get("aggregated"),
        )

    def _match_pattern(self, account_id: str, pattern: str) -> bool:
        """匹配账户ID模式（支持通配符和正则）。"""
        # 先尝试 fnmatch (通配符)
        if fnmatch.fnmatch(account_id, pattern):
            return True

        # 尝试正则匹配
        try:
            if re.match(pattern, account_id):
                return True
        except re.error:
            pass

        return False

    def get_all_views(self) -> dict[str, AccountTypeViewConfig]:
        """获取所有可用视图。"""
        if not self._config:
            return {}
        return self._config.views

    def get_view_for_type(
        self, account_type: Literal["long_term", "short_term", "aggregated"]
    ) -> Optional[AccountTypeViewConfig]:
        """获取指定类型的视图配置。"""
        if not self._config:
            return None
        return self._config.views.get(account_type)

    def add_rule(self, rule: AccountTypeRule) -> None:
        """添加新规则（运行时）。"""
        if self._config:
            self._config.rules.append(rule)

    def save_config(self) -> None:
        """保存配置到文件。"""
        if not self._config:
            return

        try:
            with open(self.config_path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
        except Exception:
            data = {}

        data["account_type_mapping"] = self._config.model_dump()

        with open(self.config_path, "w", encoding="utf-8") as f:
            yaml.dump(data, f, allow_unicode=True, default_flow_style=False)
