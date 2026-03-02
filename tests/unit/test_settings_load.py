import os

from libs.settings import get_settings


def test_settings_loads_from_env(monkeypatch):
    monkeypatch.setenv("POSTGRES_HOST", "examplehost")
    # clear cached settings
    get_settings.cache_clear()  # type: ignore[attr-defined]

    settings = get_settings()
    assert settings.postgres_host == "examplehost"

    # reset cache for other tests
    get_settings.cache_clear()  # type: ignore[attr-defined]
