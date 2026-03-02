from __future__ import annotations

from typing import List

from libs.llm.schemas import LLMMessage


def estimate_tokens(messages: List[LLMMessage]) -> int:
    """
    Rough heuristic: 1 token ~= 4 characters.
    This is intentionally conservative and should be replaced with provider-specific encoders later.
    """
    total_chars = sum(len(msg.content or "") + len(msg.role or "") for msg in messages)
    return max(1, total_chars // 4)
