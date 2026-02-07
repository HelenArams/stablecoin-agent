from decimal import Decimal

import pytest

from stablecoin_agent.approval import (
    ApprovalRequest,
    AutoApprover,
    StaticApprover,
    TerminalApprover,
)

REQ = ApprovalRequest(
    "INV-1", "Acme", "0x5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAed", Decimal(30), "base-sepolia", True
)


@pytest.mark.parametrize(
    ("answer", "ok"), [("y", True), ("YES", True), ("", False), ("n", False), ("yy", False)]
)
def test_terminal_needs_explicit_yes(answer: str, ok: bool) -> None:
    shown: list[str] = []
    d = TerminalApprover(ask=lambda _: answer, say=shown.append).decide(REQ)
    assert d.approved is ok
    assert any("INV-1" in s for s in shown)


def test_eof_is_no() -> None:
    def eof(_: str) -> str:
        raise EOFError

    assert not TerminalApprover(ask=eof, say=lambda _: None).decide(REQ).approved


def test_auto_threshold_is_strict() -> None:
    fallback = StaticApprover(False)
    auto = AutoApprover(Decimal(30), fallback)
    assert not auto.decide(REQ).approved  # 30 is not below 30
    assert fallback.asked == [REQ]
    assert AutoApprover(Decimal("30.01"), fallback).decide(REQ).by.startswith("auto")
