"""OpenBB v4 SDK 数据适配器，封装 yfinance 免费数据源。"""

from __future__ import annotations

import importlib
import os
from pathlib import Path
from typing import Any

import yaml

try:
    obb = importlib.import_module("openbb").obb
except Exception:
    obb = None

_YFINANCE_PROVIDER = "yfinance"
_DEFAULT_START_DATE = "2000-01-01"


def _load_openbb_config() -> dict[str, Any]:
    config_path = Path("configs/account_dna.yaml")
    if not config_path.exists():
        return {}
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            cfg = yaml.safe_load(f) or {}
        return cfg.get("market_data", {}).get("openbb", {})
    except Exception:
        return {}


def _provider(default: str = _YFINANCE_PROVIDER) -> str:
    cfg = _load_openbb_config()
    p = str(cfg.get("provider", default) or default)
    return p


def _apply_api_keys_from_config() -> None:
    cfg = _load_openbb_config()
    keys = cfg.get("api_keys", {}) if isinstance(cfg, dict) else {}
    fred_key = keys.get("fred") if isinstance(keys, dict) else None
    if fred_key and not os.getenv("FRED_API_KEY"):
        os.environ["FRED_API_KEY"] = str(fred_key)


class OpenBBAdapter:
    """OpenBB SDK 同步包装层，所有方法返回 Python 基础结构。"""

    def get_historical_price(
        self, symbol: str, start_date: str | None = None
    ) -> list[dict[str, Any]]:
        """获取历史价格数据。"""
        client = _require_obb()
        _apply_api_keys_from_config()
        start = start_date or _DEFAULT_START_DATE
        return client.equity.price.historical(
            symbol=symbol,
            start_date=start,
            provider=_provider(),
        )

    def get_usd_cny_rate(self) -> float:
        """获取最新 USD/CNY 汇率。"""
        client = _require_obb()
        _apply_api_keys_from_config()
        rows = client.currency.price.historical(
            symbol="USDCNY=X",
            provider=_provider(),
        )
        if not rows:
            raise ValueError("USD/CNY 数据为空")
        return float(rows[-1]["close"])

    def get_fred_series(self, series_id: str) -> list[dict[str, Any]]:
        """获取 FRED 经济数据序列。"""
        client = _require_obb()
        _apply_api_keys_from_config()
        return client.economy.fred.series(series_id=series_id)

    def get_company_news(self, symbol: str) -> list[dict[str, Any]]:
        """获取公司新闻。"""
        client = _require_obb()
        _apply_api_keys_from_config()
        return client.equity.news.company(
            symbol=symbol,
            provider=_provider(),
        )


def _require_obb() -> Any:
    if obb is None:
        raise ImportError("OpenBB 未安装，无法调用数据接口")
    return obb
