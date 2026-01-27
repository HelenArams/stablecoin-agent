"""A fake LLM that replays a fixed script. Used by every test; no network."""

from __future__ import annotations

import itertools
from collections.abc import Iterable
from typing import Any

from .base import LLMReply, Message, ToolCall, ToolSpec

_ids = itertools.count(1)


def call(name: str, **input: Any) -> ToolCall:
    return ToolCall(f"call_{next(_ids)}", name, dict(input))


class ScriptedLLM:
    def __init__(self, steps: Iterable[LLMReply | list[ToolCall] | ToolCall | str]) -> None:
        self._steps = [self._norm(s) for s in steps]
        self.seen: list[list[Message]] = []
        self.tools_offered: list[str] = []

    @staticmethod
    def _norm(step: LLMReply | list[ToolCall] | ToolCall | str) -> LLMReply:
        if isinstance(step, LLMReply):
            return step
        if isinstance(step, str):
            return LLMReply(text=step)
        if isinstance(step, ToolCall):
            return LLMReply(tool_calls=[step])
        return LLMReply(tool_calls=list(step))

    def complete(self, system: str, messages: list[Message], tools: list[ToolSpec]) -> LLMReply:
        self.seen.append([dict(m) for m in messages])
        self.tools_offered = [t.name for t in tools]
        if not self._steps:
            return LLMReply(text="(script finished)")
        return self._steps.pop(0)

    def last_tool_results(self) -> list[dict[str, Any]]:
        """tool_result blocks from the most recent user turn the model saw."""
        if not self.seen:
            return []
        content = self.seen[-1][-1].get("content")
        if not isinstance(content, list):
            return []
        return [b for b in content if b.get("type") == "tool_result"]
