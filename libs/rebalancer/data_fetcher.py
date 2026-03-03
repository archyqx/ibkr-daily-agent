"""市场数据采集原语 — MA200 计算与汇率标准化。"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class MarketWindow:
    """行情窗口。"""

    symbol: str
    closes: list[float]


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
