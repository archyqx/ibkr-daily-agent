"""Odds 引擎 — 基于规则计算场景概率。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from libs.schemas.odds import Odds


@dataclass
class OddsEngine:
    """基于规则的 odds 计算引擎（MVP 阶段）。"""

    model_version: str = "rule-v0"
    default_confidence: float = 0.5
    default_impact: int = 30

    def compute(
        self, event_id: UUID, evidence_ids: list[UUID], tags: list[str] | None = None
    ) -> Odds:
        """根据证据和标签计算 odds。

        MVP 规则：
        - 有 "bullish" 标签 → p_up 更高
        - 有 "bearish" 标签 → p_down 更高
        - 默认中性
        """
        tags = tags or []

        if "bullish" in [t.lower() for t in tags]:
            p_up, p_down, p_neutral = 0.55, 0.20, 0.25
            confidence = 0.6
            impact = 50
        elif "bearish" in [t.lower() for t in tags]:
            p_up, p_down, p_neutral = 0.20, 0.55, 0.25
            confidence = 0.6
            impact = 50
        else:
            p_up, p_down, p_neutral = 0.33, 0.33, 0.34
            confidence = self.default_confidence
            impact = self.default_impact

        return Odds(
            odds_id=uuid4(),
            event_id=event_id,
            model_version=self.model_version,
            horizon="1w",
            direction="up"
            if p_up > p_down
            else ("down" if p_down > p_up else "neutral"),
            p_up=p_up,
            p_down=p_down,
            p_neutral=p_neutral,
            impact_score=impact,
            confidence=confidence,
            drivers={"tags": tags} if tags else None,
            used_evidence_ids=evidence_ids,
            created_at=datetime.now(timezone.utc),
        )
