from datetime import UTC, datetime
from decimal import Decimal

import pytest

from stablecoin_agent.addressbook import AddressBook, Payee
from stablecoin_agent.ledger import Ledger, PaymentRecord
from stablecoin_agent.models import Invoice
from stablecoin_agent.policy import Limits, PolicyEngine

ACME = "0x5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAed"
BASE_SEPOLIA = 84532
NOW = datetime(2026, 1, 15, 12, 0, tzinfo=UTC)
FP = "f" * 64


def inv(**kw: object) -> Invoice:
    base: dict[str, object] = {
        "invoice_id": "INV-7",
        "payee": "Acme Hosting",
        "amount": "100",
        "currency": "USDC",
    }
    base.update(kw)
    return Invoice.model_validate(base)


def paid(
    invoice_id: str, amount: str, *, at: datetime = NOW, dry_run: bool = False
) -> PaymentRecord:
    return PaymentRecord(
        invoice_id=invoice_id,
        payee="Acme Hosting",
        to_address=ACME,
        amount=Decimal(amount),
        chain_id=BASE_SEPOLIA,
        fingerprint=invoice_id * 8,
        tx_hash="0xabc",
        dry_run=dry_run,
        at=at,
    )


@pytest.fixture
def ledger() -> Ledger:
    return Ledger()


@pytest.fixture
def engine(ledger: Ledger) -> PolicyEngine:
    book = AddressBook(
        [
            Payee("Acme Hosting", ACME, aliases=("ACME",)),
            Payee(
                "Small Vendor",
                "0xfB6916095ca1df60bB79Ce92cE3Ea74c37c5d359",
                max_per_payment=Decimal(50),
            ),
        ]
    )
    return PolicyEngine(Limits(Decimal(500), Decimal(1000)), book, ledger, clock=lambda: NOW)


def test_happy_path_resolves_address_from_book(engine: PolicyEngine) -> None:
    r = engine.check(inv(), chain_id=BASE_SEPOLIA, fingerprint=FP)
    assert r.allowed, r.reasons
    assert r.to_address == ACME


def test_payee_name_case_insensitive(engine: PolicyEngine) -> None:
    assert engine.check(inv(payee="ACME hosting"), chain_id=BASE_SEPOLIA, fingerprint=FP).allowed


def test_unknown_payee_blocked(engine: PolicyEngine) -> None:
    r = engine.check(inv(payee="Totally Legit Ltd"), chain_id=BASE_SEPOLIA, fingerprint=FP)
    assert not r.allowed
    assert r.to_address is None
    assert "address book" in r.summary()


def test_mismatched_address_blocked(engine: PolicyEngine) -> None:
    r = engine.check(
        inv(payee_address="0x000000000000000000000000000000000000dEaD"),
        chain_id=BASE_SEPOLIA,
        fingerprint=FP,
    )
    assert not r.allowed
    assert "does not match" in r.summary()


@pytest.mark.parametrize("chain_id", [1, 8453, 137])
def test_mainnets_refused(engine: PolicyEngine, chain_id: int) -> None:
    r = engine.check(inv(), chain_id=chain_id, fingerprint=FP)
    assert not r.allowed
    assert "mainnet" in r.summary()


def test_unknown_chain_refused(engine: PolicyEngine) -> None:
    assert not engine.check(inv(), chain_id=31337, fingerprint=FP).allowed


def test_currency_must_be_usdc(engine: PolicyEngine) -> None:
    r = engine.check(inv(currency="EUR"), chain_id=BASE_SEPOLIA, fingerprint=FP)
    assert not r.allowed
    assert "EUR" in r.summary()


def test_per_payment_limit(engine: PolicyEngine) -> None:
    assert engine.check(inv(amount="500"), chain_id=BASE_SEPOLIA, fingerprint=FP).allowed
    assert not engine.check(inv(amount="500.01"), chain_id=BASE_SEPOLIA, fingerprint=FP).allowed


def test_daily_limit_uses_ledger(engine: PolicyEngine, ledger: Ledger) -> None:
    ledger.append(paid("A", "400"))
    ledger.append(paid("B", "400"))
    r = engine.check(inv(amount="300"), chain_id=BASE_SEPOLIA, fingerprint=FP)
    assert not r.allowed
    assert "daily" in r.summary()


def test_yesterday_and_dry_runs_do_not_count(engine: PolicyEngine, ledger: Ledger) -> None:
    ledger.append(paid("A", "500", at=datetime(2026, 1, 14, 23, 0, tzinfo=UTC)))
    ledger.append(paid("B", "500", dry_run=True))
    ledger.append(paid("C", "400"))
    assert engine.check(inv(amount="500"), chain_id=BASE_SEPOLIA, fingerprint=FP).allowed


def test_duplicate_invoice_id_blocked(engine: PolicyEngine, ledger: Ledger) -> None:
    ledger.append(paid("inv-7", "100"))
    r = engine.check(inv(), chain_id=BASE_SEPOLIA, fingerprint=FP)
    assert not r.allowed
    assert "duplicate" in r.summary()


def test_duplicate_by_fingerprint_blocked(engine: PolicyEngine, ledger: Ledger) -> None:
    # same document, model read a different invoice id out of it
    ledger.append(paid("X", "100"))
    r = engine.check(inv(invoice_id="INV-7b"), chain_id=BASE_SEPOLIA, fingerprint="X" * 8)
    assert not r.allowed
    assert "duplicate" in r.summary()


def test_dry_run_is_not_a_duplicate(engine: PolicyEngine, ledger: Ledger) -> None:
    ledger.append(paid("INV-7", "100", dry_run=True))
    assert engine.check(inv(), chain_id=BASE_SEPOLIA, fingerprint=FP).allowed


def test_all_reasons_reported(engine: PolicyEngine) -> None:
    r = engine.check(inv(currency="EUR", amount="9999", payee="x"), chain_id=1, fingerprint=FP)
    assert len(r.reasons) == 5


def test_alias_resolves(engine: PolicyEngine) -> None:
    r = engine.check(inv(payee="acme"), chain_id=BASE_SEPOLIA, fingerprint=FP)
    assert r.allowed and r.to_address == ACME


def test_per_payee_cap(engine: PolicyEngine) -> None:
    r = engine.check(inv(payee="Small Vendor", amount="60"), chain_id=BASE_SEPOLIA, fingerprint=FP)
    assert not r.allowed
    assert "cap" in r.summary()


def test_bad_limits() -> None:
    with pytest.raises(ValueError):
        Limits(Decimal(100), Decimal(50))
