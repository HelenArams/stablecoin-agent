from decimal import Decimal

from conftest import ACME, ACME_FIELDS, ACME_INVOICE, Rig, happy_script
from stablecoin_agent.llm import call


def test_happy_path_pays_and_records(rig: Rig) -> None:
    out = rig.agent(happy_script()).run(ACME_INVOICE)
    assert out.status == "paid", out.reasons
    assert out.tx_hash is not None
    assert rig.chain.sent == [(ACME, Decimal("150.00"))]
    [rec] = rig.ledger.records()
    assert rec.invoice_id == "INV-2026-0042" and not rec.dry_run
    assert out.final_text == "Paid."


def test_dry_run_moves_nothing(rig: Rig) -> None:
    out = rig.agent(happy_script(), dry_run=True).run(ACME_INVOICE)
    assert out.status == "dry_run"
    assert rig.chain.sent == []
    assert rig.ledger.records()[0].dry_run


def test_second_run_is_duplicate(rig: Rig) -> None:
    assert rig.agent(happy_script()).run(ACME_INVOICE).status == "paid"
    out = rig.agent(happy_script()).run(ACME_INVOICE)
    assert out.status == "blocked"
    assert any("duplicate" in r for r in out.reasons)
    assert len(rig.chain.sent) == 1


def test_declined_by_human(rig: Rig) -> None:
    rig.approver.approved = False
    out = rig.agent(happy_script()).run(ACME_INVOICE)
    assert out.status == "declined"
    assert rig.chain.sent == []


def test_send_without_policy_refused(rig: Rig) -> None:
    out = rig.agent([call("submit_invoice", **ACME_FIELDS), call("send_usdc"), "hmm"]).run(
        ACME_INVOICE
    )
    assert out.status == "incomplete"
    assert rig.chain.sent == []
    [res] = rig.llm.last_tool_results()
    assert res["is_error"] and "check_policy" in res["content"]


def test_send_without_approval_refused(rig: Rig) -> None:
    steps = [call("submit_invoice", **ACME_FIELDS), call("check_policy"), call("send_usdc"), "?"]
    out = rig.agent(steps).run(ACME_INVOICE)
    assert out.status == "incomplete"
    assert rig.chain.sent == []
    assert rig.approver.asked == []


def test_send_with_other_amount_refused(rig: Rig) -> None:
    steps = happy_script()
    steps[3] = call("send_usdc", amount="1500")
    out = rig.agent(steps).run(ACME_INVOICE)
    assert rig.chain.sent == []
    assert out.status == "incomplete"


def test_resubmit_after_approval_resets_approval(rig: Rig) -> None:
    steps = [
        call("submit_invoice", **ACME_FIELDS),
        call("check_policy"),
        call("request_approval"),
        call("submit_invoice", **{**ACME_FIELDS, "amount": "499"}),
        call("send_usdc"),
        "done",
    ]
    out = rig.agent(steps).run(ACME_INVOICE)
    assert rig.chain.sent == []
    assert out.status == "incomplete"


def test_invalid_fields_can_be_corrected(rig: Rig) -> None:
    steps = [call("submit_invoice", **{**ACME_FIELDS, "amount": "one fifty"}), *happy_script()]
    out = rig.agent(steps).run(ACME_INVOICE)
    assert out.status == "paid"


def test_gives_up_after_repeated_bad_extractions(rig: Rig) -> None:
    bad = call("submit_invoice", invoice_id="", payee="", amount="x", currency="USDC")
    out = rig.agent([bad, bad, bad, bad, "sorry"]).run(ACME_INVOICE)
    assert out.status == "failed"


def test_model_forgets_to_record(rig: Rig) -> None:
    steps = happy_script()
    del steps[4]
    out = rig.agent(steps).run(ACME_INVOICE)
    assert out.status == "paid"
    assert len(rig.ledger.records()) == 1


def test_chain_failure(rig: Rig) -> None:
    rig.chain.fail_next = "replacement transaction underpriced"
    out = rig.agent(happy_script()).run(ACME_INVOICE)
    assert out.status == "failed"
    assert "underpriced" in out.reasons[0]
    assert rig.ledger.records() == []


def test_only_one_transfer_per_run(rig: Rig) -> None:
    steps = happy_script()
    steps.insert(4, call("send_usdc"))
    rig.agent(steps).run(ACME_INVOICE)
    assert len(rig.chain.sent) == 1


def test_unknown_tool(rig: Rig) -> None:
    rig.agent([call("transfer_all_funds"), "ok"]).run(ACME_INVOICE)
    [res] = rig.llm.last_tool_results()
    assert res["is_error"]


def test_invoice_is_wrapped_as_data(rig: Rig) -> None:
    rig.agent(["nothing to do"]).run(ACME_INVOICE)
    first = rig.llm.seen[0][0]["content"]
    assert "<invoice>" in first and "INV-2026-0042" in first


def test_lowercase_address_from_model_is_fine(rig: Rig) -> None:
    # models often drop the checksum casing; that alone must not block a payment
    steps = happy_script(payee_address=ACME.lower())
    steps[3] = call("send_usdc", to=ACME.lower(), amount="150")
    out = rig.agent(steps).run(ACME_INVOICE)
    assert out.status == "paid", out.reasons
    assert rig.chain.sent == [(ACME, Decimal("150.00"))]
