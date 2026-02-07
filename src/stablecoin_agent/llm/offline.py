"""A rule-based stand-in for the LLM so the CLI can be tried without an API key.

It pulls fields out with regexes and then walks the normal tool sequence, reacting
to tool results the same way a well-behaved model would. Good enough for the
example invoices; real invoices need the real thing.
"""

from __future__ import annotations

import json
import re
from typing import Any

from .base import LLMReply, Message, ToolSpec
from .scripted import call

_ID = re.compile(r"invoice\s*(?:no\.?|number|#)\s*:?\s*([A-Z0-9][\w-]+)", re.I)
_TOTAL = re.compile(
    r"total(?:\s+due)?\s*:?\s*\.*\s*([0-9][0-9,]*(?:\.[0-9]+)?)\s*([A-Z]{3,5})?", re.I
)
_DUE = re.compile(r"due(?:\s+date)?\s*:?\s*(\d{4}-\d{2}-\d{2})", re.I)
_ADDR = re.compile(r"\b0x[0-9a-fA-F]{40}\b")
_INVOICE = re.compile(r"<invoice>\n?(.*?)</invoice>", re.S)

_NEXT = {
    "submit_invoice": "check_policy",
    "check_policy": "request_approval",
    "request_approval": "send_usdc",
    "send_usdc": "record_payment",
}


def extract(text: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    fields: dict[str, Any] = {"payee": lines[0].title() if lines else "", "currency": "USDC"}
    if m := _ID.search(text):
        fields["invoice_id"] = m.group(1)
    if m := _TOTAL.search(text):
        fields["amount"] = m.group(1).replace(",", "")
        if m.group(2):
            fields["currency"] = m.group(2)
    if m := _DUE.search(text):
        fields["due_date"] = m.group(1)
    if m := _ADDR.search(text):
        fields["payee_address"] = m.group(0)
    return fields


class OfflineLLM:
    def __init__(self) -> None:
        self._last_tool: str | None = None

    def complete(self, system: str, messages: list[Message], tools: list[ToolSpec]) -> LLMReply:
        if len(messages) == 1:
            m = _INVOICE.search(str(messages[0]["content"]))
            self._last_tool = "submit_invoice"
            return LLMReply(tool_calls=[call("submit_invoice", **extract(m.group(1) if m else ""))])

        [result] = [b for b in messages[-1]["content"] if b.get("type") == "tool_result"]
        if result.get("is_error"):
            return LLMReply(f"Stopping: {result['content']}")
        data = json.loads(result["content"])
        if data.get("allowed") is False:
            return LLMReply("Blocked by policy: " + "; ".join(data.get("reasons", [])))
        if data.get("approved") is False:
            return LLMReply("Payment was not approved.")

        nxt = _NEXT.get(self._last_tool or "")
        if nxt is None:
            return LLMReply("Done.")
        self._last_tool = nxt
        return LLMReply(tool_calls=[call(nxt)])
