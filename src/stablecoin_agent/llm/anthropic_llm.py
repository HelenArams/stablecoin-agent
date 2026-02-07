"""LLM provider backed by the anthropic SDK. Model id comes from config / LLM_MODEL."""

from __future__ import annotations

from typing import Any, cast

import anthropic

from .base import LLMReply, Message, ToolCall, ToolSpec


class AnthropicLLM:
    def __init__(
        self,
        model: str | None,
        *,
        client: Any = None,
        max_tokens: int = 1024,
    ) -> None:
        if not model:
            raise ValueError("no model configured: set LLM_MODEL or llm_model in the config")
        self.model = model
        self.max_tokens = max_tokens
        # API key is read from the environment by the SDK itself
        self._client: Any = client if client is not None else anthropic.Anthropic(max_retries=3)

    def complete(self, system: str, messages: list[Message], tools: list[ToolSpec]) -> LLMReply:
        resp = self._client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            temperature=0,
            system=system,
            messages=cast(Any, messages),
            tools=[
                {"name": t.name, "description": t.description, "input_schema": t.input_schema}
                for t in tools
            ],
        )
        texts: list[str] = []
        calls: list[ToolCall] = []
        for block in resp.content:
            if block.type == "text":
                texts.append(block.text)
            elif block.type == "tool_use":
                calls.append(ToolCall(block.id, block.name, dict(block.input)))
        return LLMReply("\n".join(texts).strip(), calls)
