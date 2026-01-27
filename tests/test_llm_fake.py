from stablecoin_agent.llm import LLM, LLMReply, ScriptedLLM, ToolSpec, call
from stablecoin_agent.llm.base import assistant_message, tool_result_block

SPEC = [ToolSpec("noop", "does nothing", {"type": "object", "properties": {}})]


def test_replays_script_in_order() -> None:
    llm: LLM = ScriptedLLM([call("noop", x=1), "all done"])
    r1 = llm.complete("sys", [{"role": "user", "content": "hi"}], SPEC)
    assert r1.tool_calls[0].name == "noop"
    assert r1.tool_calls[0].input == {"x": 1}
    assert llm.complete("sys", [], SPEC).text == "all done"
    assert llm.complete("sys", [], SPEC).tool_calls == []


def test_message_helpers() -> None:
    c = call("noop")
    msg = assistant_message(LLMReply("thinking", [c]))
    assert [b["type"] for b in msg["content"]] == ["text", "tool_use"]
    block = tool_result_block(c.id, {"ok": True})
    assert block["content"] == '{"ok": true}'
    assert block["tool_use_id"] == c.id


def test_records_what_model_saw() -> None:
    llm = ScriptedLLM(["ok"])
    c = call("noop")
    llm.complete("s", [{"role": "user", "content": [tool_result_block(c.id, "x")]}], SPEC)
    assert llm.last_tool_results()[0]["content"] == "x"
    assert llm.tools_offered == ["noop"]
