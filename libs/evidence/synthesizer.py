"""Decision Synthesizer — 基于 Evidence Pack 合成最终决策。"""

from __future__ import annotations

from typing import Any, Literal, Optional

from libs.schemas.evidence_pack import (
    AgentOpinion,
    DecisionFactors,
    EvidenceItem,
    EvidencePack,
    EvidenceTier,
    SynthesisResult,
)


class DecisionSynthesizer:
    """决策合成引擎 — 多源证据 → 最终建议。"""

    def __init__(self):
        # 各 Agent 权重（可配置）
        self.agent_weights = {
            "fundamental_analyst": 0.30,  # 基本面分析师
            "technical_analyst": 0.25,  # 技术分析师
            "sentiment_analyst": 0.20,  # 情绪分析师
            "news_analyst": 0.15,  # 新闻分析师
            "risk_manager": 0.10,  # 风险管理师
        }

        # 技术指标权重
        self.indicator_weights = {
            "rsi": 0.20,
            "macd": 0.25,
            "bollinger_bands": 0.20,
            "ma20": 0.15,
            "ma50": 0.10,
            "ma200": 0.10,
        }

    def synthesize(
        self,
        evidence_pack: EvidencePack,
        include_user_position: bool = True,
    ) -> SynthesisResult:
        """
        合成最终决策。

        Args:
            evidence_pack: 结构化证据包
            include_user_position: 是否结合用户真实持仓

        Returns:
            SynthesisResult: 合成决策结果
        """
        # 1. 提取各层证据
        tier0_facts = evidence_pack.get_tier0_facts()
        tier1_metrics = evidence_pack.get_tier1_metrics()
        tier2_opinions = evidence_pack.get_tier2_opinions()

        # 2. 解构 TradingAgents 意见（如果有）
        agent_opinions = self._extract_agent_opinions(tier2_opinions)

        # 3. 计算技术指标信号
        technical_signals = self._analyze_technical_indicators(tier1_metrics)

        # 4. 汇总多空因素
        factors = self._aggregate_factors(
            agent_opinions=agent_opinions,
            technical_signals=technical_signals,
            tier0_facts=tier0_facts,
        )

        # 5. 计算净得分和最终决策
        net_score = factors.net_score()
        final_decision, final_confidence = self._calculate_decision(
            net_score=net_score,
            agent_opinions=agent_opinions,
        )

        # 6. 判断共识强度
        consensus_strength = self._assess_consensus(agent_opinions)

        # 7. 结合用户持仓生成操作建议
        user_position = (
            evidence_pack.get_user_position() if include_user_position else None
        )
        action_recommendation = self._generate_action_recommendation(
            decision=final_decision,
            confidence=final_confidence,
            user_position=user_position,
            net_score=net_score,
        )

        # 8. 生成完整报告
        full_report = self._generate_report(
            symbol=evidence_pack.symbol,
            agent_opinions=agent_opinions,
            technical_signals=technical_signals,
            factors=factors,
            decision=final_decision,
            confidence=final_confidence,
            user_position=user_position,
        )

        # 9. 评估风险等级
        risk_level = self._assess_risk(
            agent_opinions=agent_opinions,
            technical_signals=technical_signals,
            consensus_strength=consensus_strength,
        )

        return SynthesisResult(
            symbol=evidence_pack.symbol,
            agent_opinions=agent_opinions,
            final_decision=final_decision,
            final_confidence=final_confidence,
            consensus_strength=consensus_strength,
            bullish_factors=[factor for factor, _ in factors.bullish],
            bearish_factors=[factor for factor, _ in factors.bearish],
            neutral_factors=[factor for factor, _ in factors.neutral],
            user_position_context=user_position,
            action_recommendation=action_recommendation,
            risk_level=risk_level,
            full_report=full_report,
        )

    def _extract_agent_opinions(
        self, tier2_opinions: list[EvidenceItem]
    ) -> list[AgentOpinion]:
        """从 Tier 2 证据中提取各 Agent 意见。"""
        agent_opinions = []

        for item in tier2_opinions:
            if item.item_type == "ta_decision":
                # 整体决策（暂时作为"trading_agents"）
                agent_opinions.append(
                    AgentOpinion(
                        agent_name="trading_agents",
                        opinion=item.value,  # "buy", "sell", "hold"
                        confidence=item.confidence or 0.5,
                        reasoning=item.metadata.get("report", "")[:500],
                        key_metrics={
                            "risk_level": item.metadata.get("risk_level", "medium")
                        },
                    )
                )

        # 未来扩展：如果 TradingAgents 返回多 Agent 意见，在这里解析
        # for item in tier2_opinions:
        #     if item.item_type.startswith("ta_agent_"):
        #         agent_name = item.item_type.replace("ta_agent_", "")
        #         ...

        return agent_opinions

    def _analyze_technical_indicators(
        self, tier1_metrics: list[EvidenceItem]
    ) -> dict[str, dict[str, Any]]:
        """分析技术指标信号。"""
        signals = {}

        for item in tier1_metrics:
            if item.item_type == "rsi":
                signals["rsi"] = {
                    "value": item.value,
                    "signal": item.metadata.get("signal", "neutral"),
                    "weight": self.indicator_weights.get("rsi", 0.2),
                }

            elif item.item_type == "macd":
                signals["macd"] = {
                    "value": item.value,
                    "signal": item.metadata.get("trend", "neutral"),
                    "weight": self.indicator_weights.get("macd", 0.25),
                }

            elif item.item_type == "bollinger_bands":
                signals["bollinger_bands"] = {
                    "value": item.value,
                    "position": item.metadata.get("position", "middle"),
                    "weight": self.indicator_weights.get("bollinger_bands", 0.2),
                }

            elif item.item_type.startswith("ma"):
                signals[item.item_type] = {
                    "value": item.value,
                    "signal": item.metadata.get("signal", "neutral"),
                    "weight": self.indicator_weights.get(item.item_type, 0.1),
                }

        return signals

    def _aggregate_factors(
        self,
        agent_opinions: list[AgentOpinion],
        technical_signals: dict[str, dict[str, Any]],
        tier0_facts: list[EvidenceItem],
    ) -> DecisionFactors:
        """汇总多空因素。"""
        factors = DecisionFactors()

        # 1. Agent 意见
        for op in agent_opinions:
            weight = self.agent_weights.get(op.agent_name, 0.1) * op.confidence

            if op.opinion == "buy":
                factors.bullish.append((f"{op.agent_name} 建议买入", weight))
            elif op.opinion == "sell":
                factors.bearish.append((f"{op.agent_name} 建议卖出", weight))
            else:
                factors.neutral.append((f"{op.agent_name} 建议持有", weight))

        # 2. 技术指标
        for indicator, data in technical_signals.items():
            weight = data.get("weight", 0.1)
            signal = data.get("signal", "neutral")

            if signal == "bullish" or signal == "above" or signal == "oversold":
                factors.bullish.append((f"{indicator} 看涨信号", weight))
            elif signal == "bearish" or signal == "below" or signal == "overbought":
                factors.bearish.append((f"{indicator} 看跌信号", weight))
            else:
                factors.neutral.append((f"{indicator} 中性", weight))

        # 3. Tier 0 事实（如用户持仓盈亏）
        for fact in tier0_facts:
            if fact.item_type == "user_position":
                pnl = fact.value.get("unrealized_pnl", 0)
                if pnl > 0:
                    factors.bullish.append(("持仓盈利", 0.05))
                elif pnl < 0:
                    factors.bearish.append(("持仓亏损", 0.05))

        return factors

    def _calculate_decision(
        self,
        net_score: float,
        agent_opinions: list[AgentOpinion],
    ) -> tuple[Literal["buy", "sell", "hold"], float]:
        """
        计算最终决策和置信度。

        Returns:
            (decision, confidence): 决策和置信度 (0-1)
        """
        # 基于净得分判断
        if net_score > 0.3:
            decision = "buy"
            confidence = min(1.0, abs(net_score) + 0.3)
        elif net_score < -0.3:
            decision = "sell"
            confidence = min(1.0, abs(net_score) + 0.3)
        else:
            decision = "hold"
            confidence = 1.0 - abs(net_score)

        # 如果有多个 Agent 意见，增加置信度
        if len(agent_opinions) >= 3:
            # 检查一致性
            opinions = [op.opinion for op in agent_opinions]
            if len(set(opinions)) == 1:
                # 完全一致
                confidence = min(1.0, confidence + 0.2)
            elif len(set(opinions)) == 2:
                # 部分一致
                confidence = min(1.0, confidence + 0.1)

        return decision, round(confidence, 2)

    def _assess_consensus(
        self, agent_opinions: list[AgentOpinion]
    ) -> Literal["strong", "moderate", "weak", "divided"]:
        """评估共识强度。"""
        if not agent_opinions:
            return "weak"

        opinions = [op.opinion for op in agent_opinions]
        unique_opinions = set(opinions)

        if len(unique_opinions) == 1:
            return "strong"
        elif len(unique_opinions) == 2:
            # 检查主导意见
            most_common = max(set(opinions), key=opinions.count)
            ratio = opinions.count(most_common) / len(opinions)
            if ratio >= 0.75:
                return "moderate"
            else:
                return "weak"
        else:
            return "divided"

    def _generate_action_recommendation(
        self,
        decision: Literal["buy", "sell", "hold"],
        confidence: float,
        user_position: Optional[dict[str, Any]],
        net_score: float,
    ) -> str:
        """生成具体操作建议（考虑用户现有仓位）。"""
        if not user_position:
            # 无持仓，简单建议
            if decision == "buy":
                return f"建议买入，置信度 {confidence:.0%}。可考虑建立初始仓位。"
            elif decision == "sell":
                return f"建议卖出，置信度 {confidence:.0%}。但当前无持仓，可关注做空机会或观望。"
            else:
                return "建议持有观望，等待更明确信号。"

        # 有持仓，细化建议
        shares = user_position.get("shares", 0)
        cost = user_position.get("cost", 0)
        pct = user_position.get("pct", 0)

        if decision == "buy":
            if pct < 10:
                return (
                    f"建议买入增持（当前仓位 {pct:.1f}%）。"
                    f"置信度 {confidence:.0%}，可考虑加仓至目标仓位。"
                )
            elif pct < 25:
                return f"建议小幅加仓（当前仓位 {pct:.1f}%）。注意控制单票仓位上限。"
            else:
                return (
                    f"虽然看涨，但当前仓位已重（{pct:.1f}%）。"
                    f"建议持有现有仓位，不宜继续加仓。"
                )

        elif decision == "sell":
            unrealized_pnl = user_position.get("unrealized_pnl", 0)
            if unrealized_pnl > 0:
                return (
                    f"建议减仓止盈（盈利 ${unrealized_pnl:.2f}）。"
                    f"置信度 {confidence:.0%}，可考虑卖出 {shares * 0.3:.0f} 股锁定利润。"
                )
            else:
                return (
                    f"建议减仓止损（亏损 ${unrealized_pnl:.2f}）。"
                    f"置信度 {confidence:.0%}，注意风险控制。"
                )

        else:  # hold
            return f"建议持有现有 {shares} 股（仓位 {pct:.1f}%），暂不操作。"

    def _generate_report(
        self,
        symbol: str,
        agent_opinions: list[AgentOpinion],
        technical_signals: dict[str, dict[str, Any]],
        factors: DecisionFactors,
        decision: Literal["buy", "sell", "hold"],
        confidence: float,
        user_position: Optional[dict[str, Any]],
    ) -> str:
        """生成完整分析报告。"""
        lines = [
            f"# {symbol} 投资分析报告",
            "",
            "## 最终决策",
            f"- **决策**: {decision.upper()}",
            f"- **置信度**: {confidence:.0%}",
            "",
        ]

        # Agent 意见
        if agent_opinions:
            lines.append("## AI 代理意见")
            for op in agent_opinions:
                lines.append(
                    f"- **{op.agent_name}**: {op.opinion.upper()} "
                    f"(置信度 {op.confidence:.0%})"
                )
                lines.append(f"  - 理由：{op.reasoning[:100]}...")
            lines.append("")

        # 技术指标
        if technical_signals:
            lines.append("## 技术指标")
            for indicator, data in technical_signals.items():
                signal = data.get("signal", "neutral")
                lines.append(f"- **{indicator}**: {signal}")
            lines.append("")

        # 多空因素
        lines.append("## 多空因素对比")
        if factors.bullish:
            lines.append("### 看涨因素")
            for factor, weight in factors.bullish:
                lines.append(f"- {factor} (权重 {weight:.2f})")
        if factors.bearish:
            lines.append("### 看跌因素")
            for factor, weight in factors.bearish:
                lines.append(f"- {factor} (权重 {weight:.2f})")
        lines.append("")

        # 用户持仓上下文
        if user_position:
            lines.append("## 您的持仓")
            lines.append(f"- 持股数：{user_position.get('shares', 0):.0f} 股")
            lines.append(f"- 成本价：${user_position.get('cost', 0):.2f}")
            lines.append(f"- 仓位占比：{user_position.get('pct', 0):.1f}%")
            lines.append(f"- 未实现盈亏：${user_position.get('unrealized_pnl', 0):.2f}")
            lines.append("")

        return "\n".join(lines)

    def _assess_risk(
        self,
        agent_opinions: list[AgentOpinion],
        technical_signals: dict[str, dict[str, Any]],
        consensus_strength: Literal["strong", "moderate", "weak", "divided"],
    ) -> Literal["low", "medium", "high"]:
        """评估风险等级。"""
        risk_score = 0

        # 1. 共识强度
        if consensus_strength == "divided":
            risk_score += 2
        elif consensus_strength == "weak":
            risk_score += 1

        # 2. 技术指标分歧
        signals = [data.get("signal", "neutral") for data in technical_signals.values()]
        unique_signals = set(signals)
        if len(unique_signals) >= 3:
            risk_score += 1

        # 3. Agent 意见置信度
        if agent_opinions:
            avg_confidence = sum(op.confidence for op in agent_opinions) / len(
                agent_opinions
            )
            if avg_confidence < 0.5:
                risk_score += 1

        # 风险等级判断
        if risk_score >= 3:
            return "high"
        elif risk_score >= 1:
            return "medium"
        else:
            return "low"
