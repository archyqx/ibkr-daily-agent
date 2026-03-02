"""CLI 代理客户端 — 通过子进程调用外部 CLI 完成 LLM 请求。"""

from __future__ import annotations

import json
import subprocess

from libs.llm.schemas import LLMRequest, LLMResponse


class CLIProxyClient:
    """通过 subprocess 调用 CLI 工具的 LLM 客户端。"""

    def __init__(self, command: list[str]):
        self.command = command

    def complete(self, req: LLMRequest) -> LLMResponse:
        """将 LLMRequest 序列化为 JSON 传入 CLI stdin，解析 stdout 为 LLMResponse。"""
        payload = req.model_dump(mode="json")
        proc = subprocess.run(
            self.command,
            input=json.dumps(payload),
            text=True,
            capture_output=True,
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"CLI proxy failed: {proc.stderr.strip()}")

        data = json.loads(proc.stdout)
        return LLMResponse.model_validate(data)
