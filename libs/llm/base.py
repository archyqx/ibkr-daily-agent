from __future__ import annotations

from typing import Protocol

from libs.llm.schemas import LLMRequest, LLMResponse


class LLMClient(Protocol):
    def complete(self, req: LLMRequest) -> LLMResponse: ...
