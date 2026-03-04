import os

from libs.settings import get_settings


def test_settings_loads_from_env(monkeypatch):
    monkeypatch.setenv("POSTGRES_HOST", "examplehost")
    monkeypatch.setenv("YFINANCE_ENABLED", "false")
    monkeypatch.setenv("YFINANCE_DEFAULT_BENCHMARK", "QQQ")
    monkeypatch.setenv("YFINANCE_LOOKBACK_DAYS", "180")
    # clear cached settings
    get_settings.cache_clear()  # type: ignore[attr-defined]

    settings = get_settings()
    assert settings.postgres_host == "examplehost"
    assert settings.yfinance_enabled is False
    assert settings.yfinance_default_benchmark == "QQQ"
    assert settings.yfinance_lookback_days == 180

    # reset cache for other tests
    get_settings.cache_clear()  # type: ignore[attr-defined]
