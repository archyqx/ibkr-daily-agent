from __future__ import annotations

import time
from collections import deque
from typing import Deque, Dict, Tuple

from libs.llm.registry import get_provider, load_providers


class RateLimiter:
    def __init__(self, registry=None):
        self.registry = registry or load_providers()
        self.windows: Dict[str, Tuple[int, int, Deque[float], Deque[float]]] = {}

    def _get_limits(self, provider: str) -> Tuple[int, int]:
        entry = get_provider(provider, self.registry) or {}
        limits = entry.get("limits", {}) or {}
        rpm = int(limits.get("rpm_limit", 0) or 0)
        tpm = int(limits.get("tpm_limit", 0) or 0)
        return rpm, tpm

    def allow_request(self, provider: str, est_tokens: int) -> bool:
        now = time.time()
        rpm, tpm = self._get_limits(provider)
        rpm_deque, tpm_deque = self._get_window(provider)

        self._prune(rpm_deque, window_seconds=60, now=now)
        self._prune(tpm_deque, window_seconds=60, now=now, tokens=True)

        if rpm and len(rpm_deque) >= rpm:
            return False
        if tpm and sum(tpm_deque) + est_tokens > tpm:
            return False

        rpm_deque.append(now)
        tpm_deque.append(est_tokens)
        return True

    def _get_window(self, provider: str) -> Tuple[Deque[float], Deque[int]]:
        if provider not in self.windows:
            self.windows[provider] = (0, 0, deque(), deque())
        return self.windows[provider][2], self.windows[provider][3]

    @staticmethod
    def _prune(q: Deque, window_seconds: int, now: float, tokens: bool = False) -> None:
        while q and now - q[0] > window_seconds:
            q.popleft()
