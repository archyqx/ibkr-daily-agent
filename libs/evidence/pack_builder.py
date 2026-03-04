"""Evidence Pack Builder — 结构化证据链构建器。"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from libs.broker.ibkr_adapter import IBKRAdapter
from libs.data_services_domain.openbb_adapter import OpenBBAdapter
from libs.schemas.broker import PositionSnapshot
from libs.schemas.evidence_pack import (
    EvidenceItem,
    EvidencePack,
    EvidenceSource,
    EvidenceTier,
)
from libs.tradingagents_adapter.analyzer import TradingAgentsAnalyzer


class EvidencePackBuilder:
    """Evidence Pack 构建器 — 整合多源数据。"""

    def __init__(
        self,
        openbb: Optional[OpenBBAdapter] = None,
        ibkr: Optional[IBKRAdapter] = None,
        ta_analyzer: Optional[TradingAgentsAnalyzer] = None,
    ):
        self.openbb = openbb or OpenBBAdapter()
        self.ibkr = ibkr
        self.ta_analyzer = ta_analyzer or TradingAgentsAnalyzer(llm_provider="openai")

    async def build(
        self,
        symbol: str,
        include_tier0: bool = True,
        include_tier1: bool = True,
        include_tier2: bool = True,
        account_id: Optional[str] = None,
    ) -> EvidencePack:
        """
        构建完整 Evidence Pack。

        Args:
            symbol: 标的代码（如 AAPL）
            include_tier0: 是否包含客观事实（价格、持仓）
            include_tier1: 是否包含计算指标（RSI, MACD 等）
            include_tier2: 是否包含主观判断（AI 分析）
            account_id: IBKR 账户 ID（用于获取真实持仓）

        Returns:
            EvidencePack: 结构化证据包
        """
        pack = EvidencePack(symbol=symbol, asof=datetime.now(timezone.utc))

        tasks = []

        # Tier 0: 客观事实
        if include_tier0:
            tasks.append(self._fetch_tier0(symbol, account_id))

        # Tier 1: 计算指标
        if include_tier1:
            tasks.append(self._compute_tier1(symbol))

        # Tier 2: AI 观点
        if include_tier2:
            tasks.append(self._fetch_tier2(symbol))

        # 并行执行所有任务
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # 合并结果
        for result in results:
            if isinstance(result, Exception):
                # 记录错误但不中断整个流程
                print(f"Evidence Pack Builder 错误：{result}")
                continue
            if isinstance(result, list):
                for item in result:
                    if isinstance(item, EvidenceItem):
                        pack.add_item(item)

        return pack

    async def _fetch_tier0(
        self, symbol: str, account_id: Optional[str] = None
    ) -> list[EvidenceItem]:
        """
        获取客观事实（Tier 0）。

        包括：
        - 最新价格（OpenBB）
        - 用户持仓（IBKR，如果提供 account_id）
        - 历史价格序列（用于计算）
        """
        items: list[EvidenceItem] = []
        now = datetime.now(timezone.utc)

        # 1. 最新价格（OpenBB）
        try:
            price_data = await asyncio.to_thread(
                self.openbb.get_historical_price,
                symbol=symbol,
                start_date=(now - timedelta(days=7)).strftime("%Y-%m-%d"),
            )
            if price_data and len(price_data) > 0:
                latest_close = float(price_data[-1].get("close", 0))
                items.append(
                    EvidenceItem(
                        tier=EvidenceTier.TIER_0,
                        source=EvidenceSource.OPENBB,
                        item_type="price",
                        value=latest_close,
                        timestamp=now,
                        metadata={
                            "date": price_data[-1].get("date", ""),
                            "volume": price_data[-1].get("volume", 0),
                            "data_points": len(price_data),
                        },
                    )
                )

                # 添加历史价格序列（用于 Tier 1 计算）
                items.append(
                    EvidenceItem(
                        tier=EvidenceTier.TIER_0,
                        source=EvidenceSource.OPENBB,
                        item_type="price_history",
                        value=price_data,
                        timestamp=now,
                        metadata={"days": 7},
                    )
                )
        except Exception as e:
            print(f"获取价格数据失败：{e}")

        # 2. 用户持仓（IBKR）
        if account_id and self.ibkr:
            try:
                if not self.ibkr.is_connected:
                    await asyncio.to_thread(self.ibkr.connect)

                positions = await asyncio.to_thread(
                    self.ibkr.fetch_positions_snapshot, account_id=account_id
                )

                user_position = next((p for p in positions if p.symbol == symbol), None)

                if user_position:
                    items.append(
                        EvidenceItem(
                            tier=EvidenceTier.TIER_0,
                            source=EvidenceSource.IBKR,
                            item_type="user_position",
                            value={
                                "shares": float(user_position.quantity),
                                "cost": float(user_position.avg_cost or 0),
                                "market_value": float(user_position.market_value or 0),
                                "unrealized_pnl": float(
                                    user_position.unrealized_pnl or 0
                                ),
                                "pct": self._calculate_position_pct(
                                    user_position, positions
                                ),
                            },
                            timestamp=now,
                            metadata={
                                "conid": user_position.conid,
                                "sector": user_position.sector,
                            },
                        )
                    )
            except Exception as e:
                print(f"获取 IBKR 持仓失败：{e}")

        return items

    async def _compute_tier1(self, symbol: str) -> list[EvidenceItem]:
        """
        计算技术指标（Tier 1）。

        包括：
        - RSI (14)
        - MACD (12, 26, 9)
        - Bollinger Bands (20, 2)
        - MA20 / MA50 / MA200
        """
        items: list[EvidenceItem] = []
        now = datetime.now(timezone.utc)

        try:
            # 获取历史价格（需要至少 200 天用于 MA200）
            price_data = await asyncio.to_thread(
                self.openbb.get_historical_price,
                symbol=symbol,
                start_date=(now - timedelta(days=252)).strftime("%Y-%m-%d"),
            )

            if not price_data or len(price_data) < 14:
                print(
                    f"数据不足（{len(price_data) if price_data else 0} 条），跳过技术指标计算"
                )
                return items

            # 转换为 pandas Series（简化计算）
            import pandas as pd

            df = pd.DataFrame(price_data)
            df["date"] = pd.to_datetime(df["date"])
            df = df.sort_values("date")
            close = df["close"].astype(float)

            # 1. RSI (14)
            rsi = self._calculate_rsi(close, period=14)
            if not pd.isna(rsi):
                items.append(
                    EvidenceItem(
                        tier=EvidenceTier.TIER_1,
                        source=EvidenceSource.LOCAL_CALC,
                        item_type="rsi",
                        value=float(rsi),
                        timestamp=now,
                        metadata={
                            "period": 14,
                            "signal": self._rsi_signal(float(rsi)),
                        },
                    )
                )

            # 2. MACD (12, 26, 9)
            macd_result = self._calculate_macd(close)
            if macd_result:
                macd_line, signal_line, hist = macd_result
                items.append(
                    EvidenceItem(
                        tier=EvidenceTier.TIER_1,
                        source=EvidenceSource.LOCAL_CALC,
                        item_type="macd",
                        value={
                            "macd": float(macd_line),
                            "signal": float(signal_line),
                            "histogram": float(hist),
                        },
                        timestamp=now,
                        metadata={
                            "fast_period": 12,
                            "slow_period": 26,
                            "signal_period": 9,
                            "trend": self._macd_signal(
                                float(macd_line), float(signal_line)
                            ),
                        },
                    )
                )

            # 3. Bollinger Bands (20, 2)
            bb_result = self._calculate_bollinger_bands(close)
            if bb_result:
                upper, middle, lower = bb_result
                current_price = float(close.iloc[-1])
                items.append(
                    EvidenceItem(
                        tier=EvidenceTier.TIER_1,
                        source=EvidenceSource.LOCAL_CALC,
                        item_type="bollinger_bands",
                        value={
                            "upper": float(upper),
                            "middle": float(middle),
                            "lower": float(lower),
                            "current_price": current_price,
                        },
                        timestamp=now,
                        metadata={
                            "position": self._bb_position(
                                current_price, float(upper), float(lower), float(middle)
                            ),
                            "bandwidth": float((upper - lower) / middle)
                            if middle != 0
                            else 0,
                        },
                    )
                )

            # 4. Moving Averages
            ma_periods = [20, 50, 200]
            for period in ma_periods:
                if len(close) >= period:
                    ma_value = float(close.rolling(window=period).mean().iloc[-1])
                    current_price = float(close.iloc[-1])
                    items.append(
                        EvidenceItem(
                            tier=EvidenceTier.TIER_1,
                            source=EvidenceSource.LOCAL_CALC,
                            item_type=f"ma{period}",
                            value=ma_value,
                            timestamp=now,
                            metadata={
                                "period": period,
                                "signal": "above"
                                if current_price > ma_value
                                else "below",
                                "deviation_pct": float(
                                    ((current_price - ma_value) / ma_value) * 100
                                )
                                if ma_value != 0
                                else 0,
                            },
                        )
                    )

        except Exception as e:
            print(f"计算技术指标失败：{e}")

        return items

    async def _fetch_tier2(self, symbol: str) -> list[EvidenceItem]:
        """
        获取 AI 观点（Tier 2）。

        包括：
        - TradingAgents 完整分析（解构为多 Agent 意见）
        """
        items: list[EvidenceItem] = []
        now = datetime.now(timezone.utc)

        try:
            # 运行 TradingAgents 分析
            ta_result = await asyncio.to_thread(
                self.ta_analyzer.analyze,
                ticker=symbol,
                date=now.strftime("%Y-%m-%d"),
            )

            # 添加整体决策
            items.append(
                EvidenceItem(
                    tier=EvidenceTier.TIER_2,
                    source=EvidenceSource.TRADINGAGENTS,
                    item_type="ta_decision",
                    value=ta_result.decision,
                    timestamp=now,
                    confidence=float(ta_result.confidence),
                    metadata={
                        "risk_level": ta_result.risk_level,
                        "report": ta_result.analysis_report,
                    },
                )
            )

            # 尝试解构为多 Agent 意见（如果 TradingAgents 支持）
            # 注意：当前 adapter 只返回最终决策，未来可扩展
            if hasattr(ta_result, "agent_opinions") and ta_result.agent_opinions:
                for agent_op in ta_result.agent_opinions:
                    items.append(
                        EvidenceItem(
                            tier=EvidenceTier.TIER_2,
                            source=EvidenceSource.TRADINGAGENTS,
                            item_type=f"ta_agent_{agent_op.agent_name}",
                            value=agent_op.opinion,
                            timestamp=now,
                            confidence=float(agent_op.confidence),
                            metadata={
                                "reasoning": agent_op.reasoning,
                                "key_metrics": agent_op.key_metrics,
                            },
                        )
                    )

        except Exception as e:
            print(f"获取 TradingAgents 分析失败：{e}")

        return items

    def _calculate_position_pct(
        self, position: PositionSnapshot, all_positions: list[PositionSnapshot]
    ) -> float:
        """计算持仓占比。"""
        total_value = sum(p.market_value or 0 for p in all_positions)
        if total_value <= 0:
            return 0.0
        return (position.market_value or 0) / total_value * 100

    def _calculate_rsi(self, close: "pd.Series", period: int = 14) -> float:
        """计算 RSI（Wilder 平滑法）。"""
        import pandas as pd

        delta = close.diff()
        gain = delta.clip(lower=0)
        loss = -delta.clip(upper=0)

        # Wilder smoothing
        avg_gain = gain.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
        avg_loss = loss.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()

        rs = avg_gain / avg_loss
        rsi = 100 - (100 / (1 + rs))

        # 处理除零
        rsi = rsi.where(avg_loss != 0, 100.0).where(avg_gain != 0, 0.0)

        return float(rsi.iloc[-1]) if not pd.isna(rsi.iloc[-1]) else float("nan")

    def _calculate_macd(
        self, close: "pd.Series"
    ) -> Optional[tuple[float, float, float]]:
        """计算 MACD (12, 26, 9)。"""
        import pandas as pd

        ema_fast = close.ewm(span=12, adjust=False, min_periods=12).mean()
        ema_slow = close.ewm(span=26, adjust=False, min_periods=26).mean()

        macd_line = ema_fast - ema_slow
        signal_line = macd_line.ewm(span=9, adjust=False, min_periods=9).mean()
        histogram = macd_line - signal_line

        if pd.isna(macd_line.iloc[-1]) or pd.isna(signal_line.iloc[-1]):
            return None

        return (
            float(macd_line.iloc[-1]),
            float(signal_line.iloc[-1]),
            float(histogram.iloc[-1]),
        )

    def _calculate_bollinger_bands(
        self, close: "pd.Series"
    ) -> Optional[tuple[float, float, float]]:
        """计算布林带 (20, 2)。"""
        import pandas as pd

        middle = close.rolling(window=20, min_periods=20).mean()
        std = close.rolling(window=20, min_periods=20).std(ddof=0)

        if pd.isna(middle.iloc[-1]) or pd.isna(std.iloc[-1]):
            return None

        upper = middle + 2 * std
        lower = middle - 2 * std

        return (
            float(upper.iloc[-1]),
            float(middle.iloc[-1]),
            float(lower.iloc[-1]),
        )

    def _rsi_signal(self, rsi: float) -> str:
        """RSI 信号判断。"""
        if rsi >= 70:
            return "overbought"
        elif rsi <= 30:
            return "oversold"
        else:
            return "neutral"

    def _macd_signal(self, macd: float, signal: float) -> str:
        """MACD 信号判断。"""
        if macd > signal:
            return "bullish"
        elif macd < signal:
            return "bearish"
        else:
            return "neutral"

    def _bb_position(
        self, price: float, upper: float, lower: float, middle: float
    ) -> str:
        """价格在布林带中的位置。"""
        if price >= upper:
            return "at_upper"
        elif price <= lower:
            return "at_lower"
        elif price >= middle:
            return "above_middle"
        else:
            return "below_middle"
