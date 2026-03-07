"""市场数据采集原语 — MA200 计算与汇率标准化。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
import logging
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class MarketWindow:
    """行情窗口。"""

    symbol: str
    closes: list[float]


@dataclass
class MarketData:
    """市场数据。"""
    symbol: str
    close: float
    ma200: float
    peak: float
    history: list[float]


class RebalanceDataFetcher:
    """调仓数据采集器。"""

    @staticmethod
    def calculate_ma200(closes: list[float]) -> float:
        """计算 200 日均线。"""
        if len(closes) < 200:
            raise ValueError("至少需要 200 个收盘价")
        return sum(closes[-200:]) / 200.0

    @staticmethod
    def normalize_fx_rate(rate: float) -> float:
        """汇率标准化（正数校验）。"""
        if rate <= 0:
            raise ValueError("汇率必须为正数")
        return rate

    @staticmethod
    def fetch_price_data(symbol: str, period: str = "2y") -> dict:
        """获取价格数据（使用 yfinance）。
        
        Args:
            symbol: 标的代码（如 SPY, QQQ）
            period: 时间跨度（默认 2 年）
        
        Returns:
            dict: {close, ma200, peak, history}
        """
        try:
            import yfinance as yf
            
            ticker = yf.Ticker(symbol)
            hist = ticker.history(period=period)
            
            if hist.empty:
                raise ValueError(f"无法获取 {symbol} 的历史数据")
            
            closes = hist['Close'].tolist()
            current_close = closes[-1]
            peak = max(closes)
            ma200 = RebalanceDataFetcher.calculate_ma200(closes) if len(closes) >= 200 else closes[-1]
            
            return {
                "symbol": symbol,
                "close": current_close,
                "ma200": ma200,
                "peak": peak,
                "history": closes,
            }
            
        except ImportError:
            logger.warning("yfinance 未安装，使用模拟数据")
            return RebalanceDataFetcher._get_mock_data(symbol)
        except Exception as e:
            logger.error(f"获取 {symbol} 数据失败：{e}")
            return RebalanceDataFetcher._get_mock_data(symbol)

    @staticmethod
    def _get_mock_data(symbol: str) -> dict:
        """获取模拟数据（用于测试）。"""
        mock_data = {
            "SPY": {"close": 450.0, "ma200": 440.0, "peak": 470.0},
            "QQQ": {"close": 380.0, "ma200": 370.0, "peak": 400.0},
        }
        data = mock_data.get(symbol, {"close": 100.0, "ma200": 95.0, "peak": 105.0})
        return {
            "symbol": symbol,
            "close": data["close"],
            "ma200": data["ma200"],
            "peak": data["peak"],
            "history": [data["close"]],
        }
