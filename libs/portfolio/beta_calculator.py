"""投资组合 Beta 计算模块。"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
import importlib

import pandas as pd

from libs.settings import get_settings

try:
    yf = importlib.import_module("yfinance")
except ImportError:
    yf = None

YFINANCE_AVAILABLE = yf is not None


@dataclass
class BetaResult:
    """Beta 计算结果。"""

    portfolio_beta: float
    position_betas: dict[str, float]
    weights: dict[str, float]
    benchmark: str
    calculation_date: str


class BetaCalculator:
    """投资组合 Beta 计算器。"""

    DEFAULT_BENCHMARK: str = "SPY"
    DEFAULT_LOOKBACK_DAYS: int = 252

    def __init__(self, benchmark: str | None = None):
        settings = get_settings()
        self._yfinance_enabled: bool = settings.yfinance_enabled
        self.default_lookback_days: int = settings.yfinance_lookback_days
        self.benchmark: str = benchmark or settings.yfinance_default_benchmark
        self._cache: dict[str, float] = {}

    async def calculate_stock_beta(
        self,
        symbol: str,
        lookback_days: int | None = None,
    ) -> float:
        """计算单只股票的 Beta。"""
        if not self._yfinance_enabled:
            return 1.0
        if not YFINANCE_AVAILABLE:
            return 1.0
        if yf is None:
            return 1.0

        effective_lookback = lookback_days or self.default_lookback_days

        if symbol in self._cache:
            return self._cache[symbol]

        try:
            end_date = pd.Timestamp.now()
            start_date = end_date - pd.Timedelta(days=effective_lookback + 30)

            data = await asyncio.to_thread(
                yf.download,
                [symbol, self.benchmark],
                start=start_date,
                end=end_date,
                auto_adjust=True,
                progress=False,
            )

            if data.empty:
                return 1.0

            close_data = data["Close"]
            returns = close_data.pct_change().dropna()

            if symbol not in returns.columns or self.benchmark not in returns.columns:
                return 1.0

            stock_returns = returns[symbol]
            benchmark_returns = returns[self.benchmark]

            covariance = stock_returns.cov(benchmark_returns)
            variance = benchmark_returns.var()

            beta = covariance / variance if variance > 0 else 1.0

            self._cache[symbol] = beta
            return beta

        except Exception:
            return 1.0

    async def calculate_portfolio_beta(
        self,
        positions: dict[str, float],
    ) -> BetaResult:
        """计算投资组合 Beta。"""
        if not positions:
            return BetaResult(
                portfolio_beta=0.0,
                position_betas={},
                weights={},
                benchmark=self.benchmark,
                calculation_date=pd.Timestamp.now().isoformat(),
            )

        total_value = sum(positions.values())
        if total_value <= 0:
            return BetaResult(
                portfolio_beta=0.0,
                position_betas={symbol: 1.0 for symbol in positions},
                weights={symbol: 0.0 for symbol in positions},
                benchmark=self.benchmark,
                calculation_date=pd.Timestamp.now().isoformat(),
            )

        weights = {symbol: value / total_value for symbol, value in positions.items()}

        position_betas: dict[str, float] = {}
        for symbol in positions:
            position_betas[symbol] = await self.calculate_stock_beta(symbol)

        portfolio_beta = sum(
            weights[symbol] * position_betas[symbol] for symbol in positions
        )

        return BetaResult(
            portfolio_beta=portfolio_beta,
            position_betas=position_betas,
            weights=weights,
            benchmark=self.benchmark,
            calculation_date=pd.Timestamp.now().isoformat(),
        )
