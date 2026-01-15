from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

from stablecoin_agent.ledger import Ledger, PaymentRecord


def rec(invoice_id: str, amount: str, dry_run: bool = False) -> PaymentRecord:
    return PaymentRecord(
        invoice_id=invoice_id,
        payee="Acme Hosting",
        to_address="0x5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAed",
        amount=Decimal(amount),
        chain_id=84532,
        fingerprint="h-" + invoice_id,
        tx_hash=None if dry_run else "0x01",
        dry_run=dry_run,
        at=datetime(2026, 1, 15, 9, 30, tzinfo=UTC),
    )


def test_roundtrip_jsonl(tmp_path: Path) -> None:
    path = tmp_path / "sub" / "payments.jsonl"
    led = Ledger(path)
    led.append(rec("A", "10.25"))
    led.append(rec("B", "1", dry_run=True))

    again = Ledger(path)
    assert [r.invoice_id for r in again.records()] == ["A", "B"]
    assert again.records()[0].amount == Decimal("10.25")
    assert again.spent_on(date(2026, 1, 15)) == Decimal("10.25")


def test_duplicate_matching() -> None:
    led = Ledger()
    led.append(rec("A", "5"))
    assert led.duplicate_of(" a ", "ACME HOSTING", "other") is not None
    assert led.duplicate_of("Z", "Someone", "h-A") is not None
    assert led.duplicate_of("A", "Someone else", "other") is None
