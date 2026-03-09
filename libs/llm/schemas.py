from __future__ import annotations

from pydantic import BaseModel, Field


class LLMMessage(BaseModel):
    role: str
    content: str


class LLMRequest(BaseModel):
    provider: str
    model: str | None = None
    messages: list[LLMMessage]
    temperature: float | None = Field(default=None, ge=0.0, le=2.0)
    max_tokens: int | None = None
    task: str | None = None
    metadata: dict[str, object] | None = None


class LLMResponse(BaseModel):
    provider: str
    model: str
    text: str
    usage: dict[str, object] | None = None
    raw: dict[str, object] | None = None
