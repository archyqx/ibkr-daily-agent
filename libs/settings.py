from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class AppSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "ibkr_agent"
    postgres_user: str = "root"
    postgres_password: str = "root"

    redis_host: str = "localhost"
    redis_port: int = 6379

    ibkr_mode: str = "paper"
    ibkr_gateway_host: str = "127.0.0.1"
    ibkr_gateway_port: Optional[int] = None
    ibkr_client_id: int = 1
    ibkr_account_id: Optional[str] = None

    @property
    def ibkr_gateway_port_auto(self) -> int:
        if self.ibkr_gateway_port is not None:
            return self.ibkr_gateway_port
        return 4001 if self.ibkr_mode.lower() == "paper" else 4002

    yfinance_enabled: bool = True
    yfinance_default_benchmark: str = "SPY"
    yfinance_lookback_days: int = 252

    openai_api_key: Optional[str] = None
    gemini_api_key: Optional[str] = None
    xai_api_key: Optional[str] = None

    output_dir: str = "out"
    timezone: str = "UTC"

    llm_provider_config_path: Path = Path("configs/llm_providers.yaml")
    model_routing_config_path: Path = Path("configs/model_routing.yaml")
    account_dna_path: Path = Path("configs/account_dna.yaml")


@lru_cache(maxsize=1)
def get_settings() -> AppSettings:
    return AppSettings()
