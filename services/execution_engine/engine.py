"""执行引擎 — 处理订单生成与执行逻辑。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Literal
from uuid import UUID, uuid4

from libs.schemas.execution import OrderIntent


@dataclass
class PlaybookConfig:
    """Playbook 配置。"""

    name: str
    permission: Literal["auto", "suggest"]
    symbols: list[str]
    max_position_pct: float = 5.0
    confidence_threshold: float = 0.6


DEFAULT_PLAYBOOKS: list[PlaybookConfig] = [
    PlaybookConfig(
        name="trend_follow",
        permission="suggest",
        symbols=["QQQ", "SPY"],
        max_position_pct=5.0,
        confidence_threshold=0.6,
    ),
    PlaybookConfig(
        name="cash_parking",
        permission="auto",
        symbols=["SGOV"],
        max_position_pct=10.0,
        confidence_threshold=0.5,
    ),
]


@dataclass
class ExecutionEngine:
    """执行引擎（MVP 阶段）。"""

    playbooks: list[PlaybookConfig] = None
    evidence_tier_threshold: str = "A"

    def __post_init__(self):
        if self.playbooks is None:
            self.playbooks = DEFAULT_PLAYBOOKS

    def check_execution_gate(
        self,
        confidence: float,
        risk_pass: bool,
        evidence_tiers: list[str],
        playbook_name: str,
    ) -> tuple[bool, str]:
        """检查执行门禁。

        Returns:
            (allowed, reason)
        """
        playbook = next((p for p in self.playbooks if p.name == playbook_name), None)
        if not playbook:
            return False, f"playbook {playbook_name} not found"

        if confidence < playbook.confidence_threshold:
            return (
                False,
                f"confidence {confidence:.2f} below threshold {playbook.confidence_threshold}",
            )

        if not risk_pass:
            return False, "risk gate blocked"

        tier_ok = any(t in ["S", "A"] for t in evidence_tiers)
        if not tier_ok:
            return False, f"evidence tiers {evidence_tiers} lack S/A tier"

        return True, "passed"

    def generate_order_intent(
        self,
        account_id: str,
        symbol: str,
        side: Literal["buy", "sell"],
        quantity: float,
        playbook_name: str,
    ) -> OrderIntent:
        """生成订单意图（MVP 阶段不执行真实订单）。"""
        return OrderIntent(
            intent_id=uuid4(),
            created_at=datetime.now(timezone.utc),
            account_id=account_id,
            symbol=symbol,
            side=side,
            order_type="MKT",
            tif="DAY",
            quantity=quantity,
            status="proposed",
            strategy_tag=playbook_name,
        )
