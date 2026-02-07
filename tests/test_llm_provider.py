"""Checks the request/response mapping against a stub client. Offline."""

from types import SimpleNamespace
from typing import Any

import pytest

pytest.importorskip("anthropic")

from stablecoin_agent.llm import ToolSpec
from stablecoin_agent.llm.anthropic_llm import AnthropicLLM


class StubMessages:
    def __init__(self, content: list[Any]) -> None:
        self.content = content
        self.kwargs: dict[str, Any] = {}

    def create(self, **kwargs: Any) -> Any:
        self.kwargs = kwargs
        return SimpleNamespace(content=self.content, stop_reason="tool_use")


def test_maps_text_and_tool_use() -> None:
    stub = StubMessages(
        [
            SimpleNamespace(type="text", text="Submitting the invoice."),
            SimpleNamespace(type="tool_use", id="tu_1", name="check_policy", input={}),
        ]
    )
    llm = AnthropicLLM("test-model", client=SimpleNamespace(messages=stub))
    spec = ToolSpec("check_policy", "d", {"type": "object", "properties": {}})
    reply = llm.complete("sys", [{"role": "user", "content": "hi"}], [spec])

    assert reply.text == "Submitting the invoice."
    assert reply.tool_calls[0].id == "tu_1"
    assert stub.kwargs["model"] == "test-model"
    assert stub.kwargs["system"] == "sys"
    assert stub.kwargs["temperature"] == 0
    assert stub.kwargs["tools"][0]["input_schema"] == spec.input_schema


def test_model_is_required() -> None:
    with pytest.raises(ValueError, match="LLM_MODEL"):
        AnthropicLLM("", client=object())
