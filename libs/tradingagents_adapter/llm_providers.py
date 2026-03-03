from __future__ import annotations

from dataclasses import dataclass
import os
from typing import Literal


@dataclass
class LLMProviderConfig:
    provider: Literal["openai", "gemini", "claude", "local"]
    model: str
    api_key: str | None = None
    base_url: str | None = None

    @classmethod
    def from_env(cls) -> "LLMProviderConfig":
        provider = os.getenv("LLM_PROVIDER", "openai")

        configs: dict[str, LLMProviderConfig] = {
            "openai": cls(
                provider="openai",
                model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
                api_key=os.getenv("OPENAI_API_KEY"),
            ),
            "gemini": cls(
                provider="gemini",
                model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
                api_key=os.getenv("GEMINI_API_KEY"),
            ),
            "claude": cls(
                provider="claude",
                model=os.getenv("ANTHROPIC_MODEL", "claude-3-5-sonnet-20241022"),
                api_key=os.getenv("ANTHROPIC_API_KEY"),
            ),
            "local": cls(
                provider="local",
                model=os.getenv("LOCAL_MODEL", "llama3.2"),
                base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
            ),
        }
        return configs.get(provider, configs["openai"])
