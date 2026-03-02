from __future__ import annotations

from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class LLMMessage(BaseModel):
    role: str
    content: str


class LLMRequest(BaseModel):
    provider: str
    model: Optional[str] = None
    messages: List[LLMMessage]
    temperature: Optional[float] = Field(default=None, ge=0.0, le=2.0)
    max_tokens: Optional[int] = None
    task: Optional[str] = None
    metadata: Optional[Dict[str, object]] = None


class LLMResponse(BaseModel):
    provider: str
    model: str
    text: str
    usage: Optional[Dict[str, object]] = None
    raw: Optional[Dict[str, object]] = None
