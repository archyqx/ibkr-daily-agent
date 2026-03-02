"""CLI 代理客户端 — 通过子进程调用外部 CLI 完成 LLM 请求。"""

from __future__ import annotations

import subprocess

from libs.llm.schemas import LLMRequest, LLMResponse


class CLIProxyClient:
    """通过 subprocess 调用 CLI 工具的 LLM 客户端。"""

    def __init__(self, command: list[str]):
        self.command = command

    def complete(self, req: LLMRequest) -> LLMResponse:
        raise NotImplementedError
