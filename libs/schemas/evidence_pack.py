"""Evidence Pack 数据模型 — 结构化证据链与决策合成。"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal, Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class EvidenceTier(str, Enum):
    """证据分级：客观事实 → 计算指标 → 主观判断。"""

    TIER_0 = "tier_0"  # 客观事实（价格、持仓、财务数据）— 可验证
    TIER_1 = "tier_1"  # 计算指标（RSI, MACD, 估值分位）— 基于规则
    TIER_2 = "tier_2"  # 主观判断（AI 分析、新闻情绪）— 含置信度


class EvidenceSource(str, Enum):
    """证据来源枚举。"""

    IBKR = "ibkr"  # IBKR 真实持仓
    OPENBB = "openbb"  # OpenBB 行情数据
    YFINANCE = "yfinance"  # yfinance 备用数据源
    TRADINGAGENTS = "tradingagents"  # TradingAgents AI 分析
    LOCAL_CALC = "local_calc"  # 本地计算指标
    NEWS_API = "news_api"  # 新闻 API
    USER_INPUT = "user_input"  # 用户手动输入


class EvidenceItem(BaseModel):
    """单一证据项。"""

    id: UUID = Field(default_factory=uuid4)
    tier: EvidenceTier
    source: EvidenceSource
    item_type: str  # "price", "pe_ratio", "rsi", "ta_decision" 等
    value: Any  # 证据值（具体类型由 item_type 决定）
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    confidence: Optional[float] = Field(
        default=None, ge=0.0, le=1.0, description="仅 Tier 2 需要"
    )
    metadata: dict[str, Any] = Field(default_factory=dict)

    class Config:
        arbitrary_types_allowed = True

    def is_expired(self, max_age_seconds: int = 3600) -> bool:
        """检查证据是否过期（默认 1 小时）。"""
        if self.timestamp.tzinfo is None:
            return False
        age = (datetime.now(timezone.utc) - self.timestamp).total_seconds()
        return age > max_age_seconds


class EvidencePack(BaseModel):
    """证据包 — 结构化证据集合。"""

    id: UUID = Field(default_factory=uuid4)
    symbol: str
    asof: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    items: list[EvidenceItem] = Field(default_factory=list)

    class Config:
        arbitrary_types_allowed = True

    def add_item(self, item: EvidenceItem) -> None:
        """添加证据项。"""
        self.items.append(item)

    def get_tier0_facts(self) -> list[EvidenceItem]:
        """获取客观事实（Tier 0）。"""
        return [i for i in self.items if i.tier == EvidenceTier.TIER_0]

    def get_tier1_metrics(self) -> list[EvidenceItem]:
        """获取计算指标（Tier 1）。"""
        return [i for i in self.items if i.tier == EvidenceTier.TIER_1]

    def get_tier2_opinions(self) -> list[EvidenceItem]:
        """获取主观判断（Tier 2）。"""
        return [i for i in self.items if i.tier == EvidenceTier.TIER_2]

    def get_latest_price(self) -> Optional[float]:
        """获取最新价格（Tier 0）。"""
        price_items = [
            i
            for i in self.items
            if i.tier == EvidenceTier.TIER_0 and i.item_type == "price"
        ]
        if not price_items:
            return None
        # 按时间排序取最新
        price_items.sort(key=lambda x: x.timestamp, reverse=True)
        return price_items[0].value

    def get_user_position(self) -> Optional[dict[str, Any]]:
        """获取用户持仓信息（Tier 0）。"""
        position_items = [
            i
            for i in self.items
            if i.tier == EvidenceTier.TIER_0 and i.item_type == "user_position"
        ]
        if not position_items:
            return None
        return position_items[0].value

    def to_dict(self) -> dict[str, Any]:
        """转换为字典（用于 JSON 序列化）。"""
        return {
            "id": str(self.id),
            "symbol": self.symbol,
            "asof": self.asof.isoformat(),
            "items": [
                {
                    "id": str(item.id),
                    "tier": item.tier.value,
                    "source": item.source.value,
                    "item_type": item.item_type,
                    "value": item.value,
                    "timestamp": item.timestamp.isoformat(),
                    "confidence": item.confidence,
                    "metadata": item.metadata,
                }
                for item in self.items
            ],
        }


class AgentOpinion(BaseModel):
    """单个 Agent 的意见（用于 TradingAgents 结果解构）。"""

    agent_name: (
        str  # "fundamental_analyst", "technical_analyst", "sentiment_analyst" 等
    )
    opinion: Literal["buy", "sell", "hold", "neutral"]
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str  # 推理过程摘要
    key_metrics: dict[str, Any] = Field(default_factory=dict)  # 关键指标


class SynthesisResult(BaseModel):
    """合成决策结果。"""

    id: UUID = Field(default_factory=uuid4)
    symbol: str
    synthesis_time: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    # 多 Agent 意见
    agent_opinions: list[AgentOpinion] = Field(default_factory=list)

    # 最终决策
    final_decision: Literal["buy", "sell", "hold"] = "hold"
    final_confidence: float = Field(ge=0.0, le=1.0, default=0.0)
    consensus_strength: Literal["strong", "moderate", "weak", "divided"] = "moderate"

    # 决策依据
    bullish_factors: list[str] = Field(default_factory=list)
    bearish_factors: list[str] = Field(default_factory=list)
    neutral_factors: list[str] = Field(default_factory=list)

    # 结合用户持仓的建议
    user_position_context: Optional[dict[str, Any]] = None
    action_recommendation: str = ""  # 具体操作建议（考虑用户现有仓位）

    # 风险等级
    risk_level: Literal["low", "medium", "high"] = "medium"

    # 完整报告
    full_report: str = ""

    class Config:
        arbitrary_types_allowed = True

    def to_dict(self) -> dict[str, Any]:
        """转换为字典。"""
        return {
            "id": str(self.id),
            "symbol": self.symbol,
            "synthesis_time": self.synthesis_time.isoformat(),
            "agent_opinions": [
                {
                    "agent_name": op.agent_name,
                    "opinion": op.opinion,
                    "confidence": op.confidence,
                    "reasoning": op.reasoning,
                    "key_metrics": op.key_metrics,
                }
                for op in self.agent_opinions
            ],
            "final_decision": self.final_decision,
            "final_confidence": self.final_confidence,
            "consensus_strength": self.consensus_strength,
            "bullish_factors": self.bullish_factors,
            "bearish_factors": self.bearish_factors,
            "neutral_factors": self.neutral_factors,
            "user_position_context": self.user_position_context,
            "action_recommendation": self.action_recommendation,
            "risk_level": self.risk_level,
            "full_report": self.full_report,
        }


@dataclass
class DecisionFactors:
    """决策因子（用于合成引擎内部计算）。"""

    bullish: list[tuple[str, float]] = field(default_factory=list)  # (因素，权重)
    bearish: list[tuple[str, float]] = field(default_factory=list)
    neutral: list[tuple[str, float]] = field(default_factory=list)

    def net_score(self) -> float:
        """计算净得分（-1 到 1）。"""
        bull_score = sum(w for _, w in self.bullish)
        bear_score = sum(w for _, w in self.bearish)
        total = bull_score + bear_score
        if total == 0:
            return 0.0
        return (bull_score - bear_score) / total
