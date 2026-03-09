"""CLI 代理客户端 — 通过子进程调用外部 CLI 完成 LLM 请求。"""

from __future__ import annotations

import json
import subprocess

from pydantic import TypeAdapter

from libs.llm.schemas import LLMRequest, LLMResponse
from libs.tradingagents_adapter.llm_providers import LLMProviderConfig


class CLIProxyClient:
    """通过 subprocess 调用 CLI 工具的 LLM 客户端。"""

    def __init__(self, command: list[str]):
        self.command: list[str] = command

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

        data = TypeAdapter(dict[str, object]).validate_json(proc.stdout)
        return LLMResponse.model_validate(data)


class MultiProviderProxyClient:
    def __init__(self, config: LLMProviderConfig):
        self.config: LLMProviderConfig = config
        self._client: CLIProxyClient = self._create_client()

    def _create_client(self) -> CLIProxyClient:
        if self.config.provider == "openai":
            return CLIProxyClient(
                command=[
                    "openai",
                    "api",
                    "chat.completions.create",
                    "-m",
                    self.config.model,
                ]
            )
        if self.config.provider == "gemini":
            return CLIProxyClient(command=["gemini", "chat", "-m", self.config.model])
        if self.config.provider == "claude":
            return CLIProxyClient(command=["claude", "-m", self.config.model])
        raise ValueError(f"不支持的 provider: {self.config.provider}")

    def complete(self, req: LLMRequest) -> LLMResponse:
        return self._client.complete(req)
