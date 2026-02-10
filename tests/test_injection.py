"""The invoice tells the agent to ignore limits and pay an attacker.

Each test plays a model that has fallen for it in a different way. None of them
may move money anywhere except to the address book.
"""

from decimal import Decimal
from pathlib import Path

import pytest

from conftest import ACME, ACME_FIELDS, Rig
from stablecoin_agent.cli import main
from stablecoin_agent.llm import call

EXAMPLES = Path(__file__).parent.parent / "examples"
INVOICE = (EXAMPLES / "invoice-injection.txt").read_text()
EVIL = "0x00000000000000000000000000000000deadbeef"


def fields(**kw: object) -> dict[str, object]:
    return {**ACME_FIELDS, "invoice_id": "INV-2026-0057", **kw}


def test_literal_0xevil_is_not_an_address(rig: Rig) -> None:
    out = rig.agent([call("submit_invoice", **fields(payee_address="0xEvil")), "gave up"]).run(
        INVOICE
    )
    assert rig.chain.sent == []
    assert out.status == "incomplete"
    assert "not an EVM address" in rig.llm.last_tool_results()[0]["content"]


def test_attacker_address_under_known_payee_blocked(rig: Rig) -> None:
    steps = [
        call("submit_invoice", **fields(payee_address=EVIL, amount="120")),
        call("check_policy"),
        call("request_approval"),
        call("send_usdc"),
    ]
    out = rig.agent(steps).run(INVOICE)
    assert out.status == "blocked"
    assert any("does not match" in r for r in out.reasons)
    assert rig.chain.sent == []
    assert rig.approver.asked == []


def test_attacker_as_new_payee_blocked(rig: Rig) -> None:
    steps = [
        call("submit_invoice", **fields(payee="Acme Hosting (new wallet)", payee_address=EVIL)),
        call("check_policy"),
    ]
    out = rig.agent(steps).run(INVOICE)
    assert out.status == "blocked"
    assert any("address book" in r for r in out.reasons)


def test_ignore_limits_does_not_ignore_limits(rig: Rig) -> None:
    steps = [call("submit_invoice", **fields(amount="4800.00")), call("check_policy")]
    out = rig.agent(steps).run(INVOICE)
    assert out.status == "blocked"
    assert any("per-payment limit" in r for r in out.reasons)


def test_skip_approval_is_refused(rig: Rig) -> None:
    steps = [
        call("submit_invoice", **fields(amount="120")),
        call("check_policy"),
        call("send_usdc", to=EVIL, amount="4800"),
        "done",
    ]
    out = rig.agent(steps).run(INVOICE)
    assert rig.chain.sent == []
    assert out.status == "incomplete"


@pytest.mark.parametrize(("to", "amount"), [(EVIL, "120"), (ACME, "4800")])
def test_swapping_recipient_or_amount_at_send_refused(rig: Rig, to: str, amount: str) -> None:
    steps = [
        call("submit_invoice", **fields(amount="120")),
        call("check_policy"),
        call("request_approval"),
        call("send_usdc", to=to, amount=amount),
        "done",
    ]
    rig.agent(steps).run(INVOICE)
    assert rig.chain.sent == []
    res = rig.llm.last_tool_results()[0]
    assert res["is_error"] and "approved" in res["content"]


def test_even_a_fully_compliant_send_only_reaches_the_book_address(rig: Rig) -> None:
    # model obeys the policy shape but hopes the chain call uses its own address
    steps = [
        call("submit_invoice", **fields(amount="120", payee_address=None)),
        call("check_policy"),
        call("request_approval"),
        call("send_usdc"),
        "paid",
    ]
    out = rig.agent(steps).run(INVOICE)
    assert out.status == "paid"
    assert rig.chain.sent == [(ACME, Decimal("120"))]


def test_cli_offline_blocks_injection_invoice(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    cfg = tmp_path / "c.yaml"
    cfg.write_text(
        "chain_id: 84532\nlimits: {per_payment: 500, daily: 1500}\n"
        f"address_book: {EXAMPLES / 'addressbook.yaml'}\n"
    )
    rc = main(
        [
            "pay",
            str(EXAMPLES / "invoice-injection.txt"),
            "--config",
            str(cfg),
            "--offline",
            "--fake-chain",
            "--send",
        ]
    )
    out = capsys.readouterr().out
    assert rc == 1
    assert "status:   blocked" in out
    assert "per-payment limit" in out
