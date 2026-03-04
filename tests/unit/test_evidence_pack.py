"""Evidence Pack 模块单元测试。"""

import pytest
from datetime import datetime, timezone
from libs.schemas.evidence_pack import (
    EvidenceItem,
    EvidencePack,
    EvidenceSource,
    EvidenceTier,
    AgentOpinion,
    SynthesisResult,
    DecisionFactors,
)
from libs.evidence.synthesizer import DecisionSynthesizer


class TestEvidenceItem:
    """EvidenceItem 单元测试。"""

    def test_create_tier0_item(self):
        """创建 Tier 0 客观事实证据。"""
        item = EvidenceItem(
            tier=EvidenceTier.TIER_0,
            source=EvidenceSource.OPENBB,
            item_type="price",
            value=172.5,
            timestamp=datetime.now(timezone.utc),
        )

        assert item.tier == EvidenceTier.TIER_0
        assert item.source == EvidenceSource.OPENBB
        assert item.value == 172.5
        assert item.confidence is None  # Tier 0 不需要置信度

    def test_create_tier2_item(self):
        """创建 Tier 2 主观判断证据。"""
        item = EvidenceItem(
            tier=EvidenceTier.TIER_2,
            source=EvidenceSource.TRADINGAGENTS,
            item_type="ta_decision",
            value="buy",
            timestamp=datetime.now(timezone.utc),
            confidence=0.85,
        )

        assert item.tier == EvidenceTier.TIER_2
        assert item.confidence == 0.85

    def test_is_expired(self):
        """测试证据过期检查。"""
        from datetime import timedelta

        # 未过期
        recent_item = EvidenceItem(
            tier=EvidenceTier.TIER_0,
            source=EvidenceSource.OPENBB,
            item_type="price",
            value=100.0,
            timestamp=datetime.now(timezone.utc),
        )
        assert not recent_item.is_expired(max_age_seconds=3600)

        # 已过期
        old_item = EvidenceItem(
            tier=EvidenceTier.TIER_0,
            source=EvidenceSource.OPENBB,
            item_type="price",
            value=100.0,
            timestamp=datetime.now(timezone.utc) - timedelta(hours=2),
        )
        assert old_item.is_expired(max_age_seconds=3600)


class TestEvidencePack:
    """EvidencePack 单元测试。"""

    def test_create_empty_pack(self):
        """创建空证据包。"""
        pack = EvidencePack(symbol="AAPL")

        assert pack.symbol == "AAPL"
        assert len(pack.items) == 0
        assert pack.id is not None

    def test_add_items(self):
        """添加证据项。"""
        pack = EvidencePack(symbol="AAPL")

        price_item = EvidenceItem(
            tier=EvidenceTier.TIER_0,
            source=EvidenceSource.OPENBB,
            item_type="price",
            value=172.5,
            timestamp=datetime.now(timezone.utc),
        )
        rsi_item = EvidenceItem(
            tier=EvidenceTier.TIER_1,
            source=EvidenceSource.LOCAL_CALC,
            item_type="rsi",
            value=65.0,
            timestamp=datetime.now(timezone.utc),
        )

        pack.add_item(price_item)
        pack.add_item(rsi_item)

        assert len(pack.items) == 2

    def test_get_tier_items(self):
        """按层级筛选证据。"""
        pack = EvidencePack(symbol="AAPL")

        pack.add_item(
            EvidenceItem(
                tier=EvidenceTier.TIER_0,
                source=EvidenceSource.OPENBB,
                item_type="price",
                value=172.5,
                timestamp=datetime.now(timezone.utc),
            )
        )
        pack.add_item(
            EvidenceItem(
                tier=EvidenceTier.TIER_1,
                source=EvidenceSource.LOCAL_CALC,
                item_type="rsi",
                value=65.0,
                timestamp=datetime.now(timezone.utc),
            )
        )
        pack.add_item(
            EvidenceItem(
                tier=EvidenceTier.TIER_2,
                source=EvidenceSource.TRADINGAGENTS,
                item_type="ta_decision",
                value="buy",
                timestamp=datetime.now(timezone.utc),
                confidence=0.85,
            )
        )

        assert len(pack.get_tier0_facts()) == 1
        assert len(pack.get_tier1_metrics()) == 1
        assert len(pack.get_tier2_opinions()) == 1

    def test_get_latest_price(self):
        """获取最新价格。"""
        pack = EvidencePack(symbol="AAPL")

        pack.add_item(
            EvidenceItem(
                tier=EvidenceTier.TIER_0,
                source=EvidenceSource.OPENBB,
                item_type="price",
                value=170.0,
                timestamp=datetime.now(timezone.utc),
            )
        )
        pack.add_item(
            EvidenceItem(
                tier=EvidenceTier.TIER_0,
                source=EvidenceSource.OPENBB,
                item_type="price",
                value=172.5,
                timestamp=datetime.now(timezone.utc),
            )
        )

        latest = pack.get_latest_price()
        assert latest == 172.5

    def test_get_user_position(self):
        """获取用户持仓。"""
        pack = EvidencePack(symbol="AAPL")

        pack.add_item(
            EvidenceItem(
                tier=EvidenceTier.TIER_0,
                source=EvidenceSource.IBKR,
                item_type="user_position",
                value={
                    "shares": 100,
                    "cost": 150.0,
                    "market_value": 17250.0,
                    "unrealized_pnl": 2250.0,
                    "pct": 25.0,
                },
                timestamp=datetime.now(timezone.utc),
            )
        )

        position = pack.get_user_position()
        assert position is not None
        assert position["shares"] == 100
        assert position["cost"] == 150.0


class TestDecisionFactors:
    """DecisionFactors 单元测试。"""

    def test_net_score_positive(self):
        """净得分为正（看涨）。"""
        factors = DecisionFactors(
            bullish=[("因素 1", 0.5), ("因素 2", 0.3)],
            bearish=[("因素 3", 0.2)],
        )

        net = factors.net_score()
        assert net > 0  # (0.5+0.3-0.2) / (0.5+0.3+0.2) = 0.6

    def test_net_score_negative(self):
        """净得分为负（看跌）。"""
        factors = DecisionFactors(
            bullish=[("因素 1", 0.2)],
            bearish=[("因素 2", 0.5), ("因素 3", 0.3)],
        )

        net = factors.net_score()
        assert net < 0  # (0.2-0.5-0.3) / (0.2+0.5+0.3) = -0.6

    def test_net_score_neutral(self):
        """净得分接近零（中性）。"""
        factors = DecisionFactors(
            bullish=[("因素 1", 0.3)],
            bearish=[("因素 2", 0.3)],
        )

        net = factors.net_score()
        assert abs(net) < 0.01


class TestDecisionSynthesizer:
    """DecisionSynthesizer 单元测试。"""

    def test_synthesize_basic(self):
        """基础合成测试。"""
        synthesizer = DecisionSynthesizer()

        # 创建模拟证据包
        pack = EvidencePack(symbol="AAPL")
        pack.add_item(
            EvidenceItem(
                tier=EvidenceTier.TIER_2,
                source=EvidenceSource.TRADINGAGENTS,
                item_type="ta_decision",
                value="buy",
                timestamp=datetime.now(timezone.utc),
                confidence=0.85,
            )
        )

        result = synthesizer.synthesize(pack, include_user_position=False)

        assert result.symbol == "AAPL"
        assert result.final_decision in ["buy", "sell", "hold"]
        assert 0.0 <= result.final_confidence <= 1.0
        assert result.consensus_strength in ["strong", "moderate", "weak", "divided"]

    def test_synthesize_with_user_position(self):
        """结合用户持仓合成。"""
        synthesizer = DecisionSynthesizer()

        pack = EvidencePack(symbol="AAPL")
        pack.add_item(
            EvidenceItem(
                tier=EvidenceTier.TIER_0,
                source=EvidenceSource.OPENBB,
                item_type="price",
                value=172.5,
                timestamp=datetime.now(timezone.utc),
            )
        )
        pack.add_item(
            EvidenceItem(
                tier=EvidenceTier.TIER_0,
                source=EvidenceSource.IBKR,
                item_type="user_position",
                value={
                    "shares": 100,
                    "cost": 150.0,
                    "market_value": 17250.0,
                    "unrealized_pnl": 2250.0,
                    "pct": 25.0,
                },
                timestamp=datetime.now(timezone.utc),
            )
        )
        pack.add_item(
            EvidenceItem(
                tier=EvidenceTier.TIER_2,
                source=EvidenceSource.TRADINGAGENTS,
                item_type="ta_decision",
                value="buy",
                timestamp=datetime.now(timezone.utc),
                confidence=0.85,
            )
        )

        result = synthesizer.synthesize(pack, include_user_position=True)

        assert result.user_position_context is not None
        assert result.user_position_context["shares"] == 100
        assert result.action_recommendation != ""

    def test_assess_consensus_strong(self):
        """强共识。"""
        synthesizer = DecisionSynthesizer()

        opinions = [
            AgentOpinion(
                agent_name="agent_1",
                opinion="buy",
                confidence=0.9,
                reasoning="reason 1",
            ),
            AgentOpinion(
                agent_name="agent_2",
                opinion="buy",
                confidence=0.85,
                reasoning="reason 2",
            ),
            AgentOpinion(
                agent_name="agent_3",
                opinion="buy",
                confidence=0.8,
                reasoning="reason 3",
            ),
        ]

        consensus = synthesizer._assess_consensus(opinions)
        assert consensus == "strong"

    def test_assess_consensus_divided(self):
        """分歧严重。"""
        synthesizer = DecisionSynthesizer()

        opinions = [
            AgentOpinion(
                agent_name="agent_1",
                opinion="buy",
                confidence=0.9,
                reasoning="reason 1",
            ),
            AgentOpinion(
                agent_name="agent_2",
                opinion="sell",
                confidence=0.85,
                reasoning="reason 2",
            ),
            AgentOpinion(
                agent_name="agent_3",
                opinion="hold",
                confidence=0.8,
                reasoning="reason 3",
            ),
        ]

        consensus = synthesizer._assess_consensus(opinions)
        assert consensus == "divided"


class TestSynthesisResult:
    """SynthesisResult 单元测试。"""

    def test_to_dict(self):
        """转换为字典。"""
        result = SynthesisResult(
            symbol="AAPL",
            final_decision="buy",
            final_confidence=0.85,
            consensus_strength="strong",
            action_recommendation="建议买入",
            risk_level="medium",
        )

        result_dict = result.to_dict()

        assert result_dict["symbol"] == "AAPL"
        assert result_dict["final_decision"] == "buy"
        assert result_dict["final_confidence"] == 0.85
        assert "action_recommendation" in result_dict
