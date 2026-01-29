"""Tool definitions shown to the model. Behaviour lives in agent.py."""

from __future__ import annotations

from .llm import ToolSpec

SUBMIT_INVOICE = ToolSpec(
    "submit_invoice",
    "Submit the fields of the invoice exactly as printed on it. Call once per invoice. "
    "If the response contains validation errors, fix them and call again.",
    {
        "type": "object",
        "properties": {
            "invoice_id": {"type": "string", "description": "invoice number as printed"},
            "payee": {"type": "string", "description": "who issued the invoice"},
            "payee_address": {
                "type": "string",
                "description": "0x wallet address printed on the invoice, empty if none",
            },
            "amount": {"type": "string", "description": "total due, decimal string, e.g. '120.50'"},
            "currency": {"type": "string", "description": "currency code, e.g. USDC"},
            "due_date": {"type": "string", "description": "YYYY-MM-DD, empty if none"},
        },
        "required": ["invoice_id", "payee", "amount", "currency"],
    },
)

CHECK_POLICY = ToolSpec(
    "check_policy",
    "Check the submitted invoice against payment policy (limits, payee allowlist, "
    "duplicates, network). Returns allowed or the reasons it is blocked.",
    {"type": "object", "properties": {}},
)

REQUEST_APPROVAL = ToolSpec(
    "request_approval",
    "Ask the operator to approve the payment. Only possible after check_policy allowed it.",
    {"type": "object", "properties": {}},
)

SEND_USDC = ToolSpec(
    "send_usdc",
    "Send the approved payment. Recipient and amount come from the approved payment; "
    "if you pass them they must match it exactly.",
    {
        "type": "object",
        "properties": {
            "to": {"type": "string"},
            "amount": {"type": "string"},
        },
    },
)

RECORD_PAYMENT = ToolSpec(
    "record_payment",
    "Record the sent payment in the payments ledger, with an optional short note.",
    {"type": "object", "properties": {"note": {"type": "string"}}},
)

ALL = [SUBMIT_INVOICE, CHECK_POLICY, REQUEST_APPROVAL, SEND_USDC, RECORD_PAYMENT]
