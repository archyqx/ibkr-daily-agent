"""AI 分析结果数据模型。"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Literal, Optional
from uuid import UUID, uuid4


@dataclass
class AnalysisResult:
    """TradingAgents AI 分析结果。"""

    # 基本信息
    id: UUID = field(default_factory=uuid4)
    symbol: str = ""
    analysis_time: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    # 决策结果
    decision: Literal["buy", "sell", "hold"] = "hold"
    confidence: float = 0.0  # 0-1
    risk_level: Literal["low", "medium", "high"] = "medium"

    # 多 provider 结果（用于交叉验证）
    provider_results: dict = field(default_factory=dict)
    consensus_method: str = "single"  # single, weighted_vote, unanimous

    # 报告内容
    summary: str = ""  # 一句话摘要
    full_report: str = ""  # 完整分析报告

    # 关联信息
    triggered_by: str = "user"  # user/system/auto
    related_order_id: Optional[UUID] = None  # 关联的订单ID
    account_type: Optional[str] = None  # long_term/short_term

    # 有效期（缓存策略）
    expires_at: Optional[datetime] = None

    def __post_init__(self):
        """自动设置默认过期时间（1小时后）。"""
        if self.expires_at is None:
            self.expires_at = self.analysis_time + timedelta(hours=1)

    def is_expired(self) -> bool:
        """检查分析结果是否已过期。"""
        if self.expires_at is None:
            return False
        return datetime.now(timezone.utc) > self.expires_at

    def to_dict(self) -> dict:
        """转换为字典（用于 JSON 序列化）。"""
        return {
            "id": str(self.id),
            "symbol": self.symbol,
            "analysis_time": self.analysis_time.isoformat(),
            "decision": self.decision,
            "confidence": self.confidence,
            "risk_level": self.risk_level,
            "provider_results": self.provider_results,
            "consensus_method": self.consensus_method,
            "summary": self.summary,
            "full_report": self.full_report,
            "triggered_by": self.triggered_by,
            "related_order_id": str(self.related_order_id)
            if self.related_order_id
            else None,
            "account_type": self.account_type,
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
        }

    @classmethod
    def from_raw_analysis(
        cls,
        symbol: str,
        raw_result: object,  # TradingAgents 返回的原始对象
        triggered_by: str = "user",
        account_type: Optional[str] = None,
    ) -> "AnalysisResult":
        """从 TradingAgents 原始结果创建标准化对象。"""
        return cls(
            symbol=symbol,
            decision=getattr(raw_result, "decision", "hold"),
            confidence=getattr(raw_result, "confidence", 0.0),
            summary=getattr(raw_result, "analysis_report", "")[:200],  # 前200字作为摘要
            full_report=getattr(raw_result, "analysis_report", ""),
            triggered_by=triggered_by,
            account_type=account_type,
        )
