from __future__ import annotations

import libs.data_services_domain.openbb_adapter as mod
from libs.data_services_domain.openbb_adapter import OpenBBAdapter


def test_get_historical_price_returns_list_of_dicts(monkeypatch):
    calls = {}

    class FakeEquityPrice:
        @staticmethod
        def historical(*, symbol, start_date, provider):
            calls["symbol"] = symbol
            calls["start_date"] = start_date
            calls["provider"] = provider
            return [
                {"date": "2026-03-01", "close": 180.0},
                {"date": "2026-03-02", "close": 181.5},
            ]

    class FakeEquity:
        price = FakeEquityPrice

    class FakeOBB:
        equity = FakeEquity

    monkeypatch.setattr(mod, "obb", FakeOBB)

    adapter = OpenBBAdapter()
    out = adapter.get_historical_price("AAPL", start_date="2026-03-01")

    assert isinstance(out, list)
    assert out and isinstance(out[0], dict)
    assert out[0]["date"] == "2026-03-01"
    assert out[0]["close"] == 180.0
    assert calls["provider"] == "yfinance"
    assert calls["symbol"] == "AAPL"


def test_get_historical_price_allows_omitting_start_date(monkeypatch):
    calls = {}

    class FakeEquityPrice:
        @staticmethod
        def historical(*, symbol, start_date, provider):
            calls["start_date"] = start_date
            calls["provider"] = provider
            calls["symbol"] = symbol
            return [{"date": "2026-03-01", "close": 180.0}]

    class FakeEquity:
        price = FakeEquityPrice

    class FakeOBB:
        equity = FakeEquity

    monkeypatch.setattr(mod, "obb", FakeOBB)

    adapter = OpenBBAdapter()
    out = adapter.get_historical_price("AAPL")

    assert out and out[0]["close"] == 180.0
    assert calls["provider"] == "yfinance"
    assert calls["symbol"] == "AAPL"
    assert calls["start_date"] == "2000-01-01"


def test_get_usd_cny_rate_returns_float(monkeypatch):
    calls = {}

    class FakeCurrencyPrice:
        @staticmethod
        def historical(*, symbol, provider):
            calls["symbol"] = symbol
            calls["provider"] = provider
            return [{"close": 7.12}]

    class FakeCurrency:
        price = FakeCurrencyPrice

    class FakeOBB:
        currency = FakeCurrency

    monkeypatch.setattr(mod, "obb", FakeOBB)

    adapter = OpenBBAdapter()
    out = adapter.get_usd_cny_rate()

    assert isinstance(out, float)
    assert out == 7.12
    assert calls["provider"] == "yfinance"
    assert calls["symbol"] == "USDCNY=X"


def test_get_usd_cny_rate_raises_on_empty(monkeypatch):
    class FakeCurrencyPrice:
        @staticmethod
        def historical(*, symbol, provider):
            return []

    class FakeCurrency:
        price = FakeCurrencyPrice

    class FakeOBB:
        currency = FakeCurrency

    monkeypatch.setattr(mod, "obb", FakeOBB)

    import pytest

    adapter = OpenBBAdapter()
    with pytest.raises(ValueError, match="USD/CNY"):
        adapter.get_usd_cny_rate()


def test_get_fred_series_returns_list_of_dicts(monkeypatch):
    class FakeFred:
        @staticmethod
        def series(*, series_id):
            return [{"date": "2026-03-01", "value": 100.0}]

    class FakeEconomy:
        fred = FakeFred

    class FakeOBB:
        economy = FakeEconomy

    monkeypatch.setattr(mod, "obb", FakeOBB)

    adapter = OpenBBAdapter()
    out = adapter.get_fred_series("DGS10")

    assert isinstance(out, list)
    assert out and out[0]["date"] == "2026-03-01"


def test_get_company_news_returns_list_of_dicts(monkeypatch):
    class FakeEquityNews:
        @staticmethod
        def company(*, symbol, provider):
            return [
                {
                    "published_at": "2026-03-02T00:00:00Z",
                    "title": "x",
                    "url": "https://e.com",
                }
            ]

    class FakeEquity:
        news = FakeEquityNews

    class FakeOBB:
        equity = FakeEquity

    monkeypatch.setattr(mod, "obb", FakeOBB)

    adapter = OpenBBAdapter()
    out = adapter.get_company_news("AAPL")

    assert isinstance(out, list)
    assert out and out[0]["title"] == "x"
