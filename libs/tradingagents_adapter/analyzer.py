from __future__ import annotations

import importlib
import os
from pathlib import Path
from dataclasses import dataclass
from types import ModuleType
from typing import Literal, Protocol, cast

from libs.settings import get_settings
import yaml


@dataclass
class AnalysisResult:
    ticker: str
    date: str
    decision: Literal["buy", "sell", "hold"]
    confidence: float
    analysis_report: str
    risk_level: str


class _Decision(Protocol):
    decision: str
    confidence: float
    analysis_report: str


class _TradingGraph(Protocol):
    def propagate(self, ticker: str, date: str) -> tuple[object, _Decision]: ...


class _TradingGraphFactory(Protocol):
    def __call__(self, *, debug: bool, config: dict[str, object]) -> _TradingGraph: ...


class TradingAgentsAnalyzer:
    def __init__(self, llm_provider: str = "openai"):
        self.llm_provider: str = llm_provider
        self._ta: _TradingGraph | None = None

    def _init_tradingagents(self) -> None:
        self._ensure_provider_api_key()
        try:
            default_config_module = importlib.import_module("tradingagents.default_config")
            trading_graph_module = importlib.import_module("tradingagents.graph.trading_graph")
        except ImportError as exc:
            raise ImportError("需要安装 tradingagents: pip install tradingagents") from exc

        default_config = self._read_default_config(default_config_module)
        trading_graph = self._read_trading_graph_factory(trading_graph_module)

        config = default_config.copy()
        config["llm_provider"] = self.llm_provider
        self._ta = trading_graph(debug=False, config=config)

    def _ensure_provider_api_key(self) -> None:
        provider = self.llm_provider.lower().strip()
        settings = get_settings()

        config_key = ""
        try:
            config_path = Path("configs/account_dna.yaml")
            if config_path.exists():
                with open(config_path, encoding="utf-8") as f:
                    cfg = yaml.safe_load(f) or {}
                api_services = cfg.get("api_services", {})
                ta_cfg = api_services.get("tradingagents", {})
                provider_keys = ta_cfg.get("provider_api_keys", {})
                if isinstance(provider_keys, dict):
                    config_key = str(provider_keys.get(provider, "") or "").strip()
        except Exception:
            config_key = ""

        if provider == "openai":
            env_key = os.getenv("OPENAI_API_KEY", "").strip()
            settings_key = (settings.openai_api_key or "").strip()
            candidate = env_key or settings_key or config_key
            if candidate and candidate.lower() != "changeme":
                os.environ["OPENAI_API_KEY"] = candidate
                return
            raise RuntimeError(
                "未配置 OPENAI_API_KEY。请在 .env 设置 OPENAI_API_KEY=你的密钥，"
                "或在“数据与模型配置”页面先配置后再测试。"
            )

    def _read_default_config(self, module: ModuleType) -> dict[str, object]:
        raw: object = getattr(module, "DEFAULT_CONFIG", None)
        if not isinstance(raw, dict):
            raise RuntimeError("TradingAgents DEFAULT_CONFIG 格式不正确")
        return cast(dict[str, object], raw)

    def _read_trading_graph_factory(self, module: ModuleType) -> _TradingGraphFactory:
        raw: object = getattr(module, "TradingAgentsGraph", None)
        if raw is None or not callable(raw):
            raise RuntimeError("TradingAgentsGraph 不可用")
        return cast(_TradingGraphFactory, raw)

    def analyze(self, ticker: str, date: str) -> AnalysisResult:
        if self._ta is None:
            self._init_tradingagents()
        assert self._ta is not None

        _, decision = self._ta.propagate(ticker, date)
        raw_decision = decision.decision
        if raw_decision not in {"buy", "sell", "hold"}:
            raw_decision = "hold"

        return AnalysisResult(
            ticker=ticker,
            date=date,
            decision=cast(Literal["buy", "sell", "hold"], raw_decision),
            confidence=float(decision.confidence),
            analysis_report=decision.analysis_report,
            risk_level="medium",
        )
