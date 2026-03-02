from __future__ import annotations

from libs.llm.base import LLMClient
from libs.llm.schemas import LLMRequest, LLMResponse


class OpenAIClientStub(LLMClient):
    def complete(self, req: LLMRequest) -> LLMResponse:
        raise NotImplementedError("OpenAI client stub has no network implementation")


class GeminiClientStub(LLMClient):
    def complete(self, req: LLMRequest) -> LLMResponse:
        raise NotImplementedError("Gemini client stub has no network implementation")


class XAIClientStub(LLMClient):
    def complete(self, req: LLMRequest) -> LLMResponse:
        raise NotImplementedError("xAI client stub has no network implementation; uses OpenAI-compatible API")
