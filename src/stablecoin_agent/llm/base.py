"""Provider-neutral shapes for a tool-using chat model.

Messages use the common role + content-blocks layout (text / tool_use / tool_result),
which maps 1:1 to the provider SDK and is easy to fake.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Protocol

Message = dict[str, Any]


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    input_schema: dict[str, Any]


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    input: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class LLMReply:
    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)


class LLM(Protocol):
    def complete(self, system: str, messages: list[Message], tools: list[ToolSpec]) -> LLMReply: ...


def assistant_message(reply: LLMReply) -> Message:
    blocks: list[dict[str, Any]] = []
    if reply.text:
        blocks.append({"type": "text", "text": reply.text})
    for c in reply.tool_calls:
        blocks.append({"type": "tool_use", "id": c.id, "name": c.name, "input": c.input})
    return {"role": "assistant", "content": blocks}


def tool_result_block(call_id: str, result: Any, *, is_error: bool = False) -> dict[str, Any]:
    content = result if isinstance(result, str) else json.dumps(result, default=str)
    return {"type": "tool_result", "tool_use_id": call_id, "content": content, "is_error": is_error}
