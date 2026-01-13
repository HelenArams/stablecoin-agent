from decimal import Decimal

import pytest

from stablecoin_agent.addressbook import AddressBook, Payee
from stablecoin_agent.models import Invoice
from stablecoin_agent.policy import Limits, PolicyEngine

ACME = "0x5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAed"
BASE_SEPOLIA = 84532


def inv(**kw: object) -> Invoice:
    base: dict[str, object] = {
        "invoice_id": "INV-7",
        "payee": "Acme Hosting",
        "amount": "100",
        "currency": "USDC",
    }
    base.update(kw)
    return Invoice.model_validate(base)


@pytest.fixture
def engine() -> PolicyEngine:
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
    return PolicyEngine(Limits(Decimal(500), Decimal(1000)), book)


def test_happy_path_resolves_address_from_book(engine: PolicyEngine) -> None:
    r = engine.check(inv(), chain_id=BASE_SEPOLIA)
    assert r.allowed, r.reasons
    assert r.to_address == ACME


def test_payee_name_case_insensitive(engine: PolicyEngine) -> None:
    assert engine.check(inv(payee="ACME hosting"), chain_id=BASE_SEPOLIA).allowed


def test_unknown_payee_blocked(engine: PolicyEngine) -> None:
    r = engine.check(inv(payee="Totally Legit Ltd"), chain_id=BASE_SEPOLIA)
    assert not r.allowed
    assert r.to_address is None
    assert "address book" in r.summary()


def test_mismatched_address_blocked(engine: PolicyEngine) -> None:
    r = engine.check(
        inv(payee_address="0x000000000000000000000000000000000000dEaD"), chain_id=BASE_SEPOLIA
    )
    assert not r.allowed
    assert "does not match" in r.summary()


@pytest.mark.parametrize("chain_id", [1, 8453, 137])
def test_mainnets_refused(engine: PolicyEngine, chain_id: int) -> None:
    r = engine.check(inv(), chain_id=chain_id)
    assert not r.allowed
    assert "mainnet" in r.summary()


def test_unknown_chain_refused(engine: PolicyEngine) -> None:
    assert not engine.check(inv(), chain_id=31337).allowed


def test_currency_must_be_usdc(engine: PolicyEngine) -> None:
    r = engine.check(inv(currency="EUR"), chain_id=BASE_SEPOLIA)
    assert not r.allowed
    assert "EUR" in r.summary()


def test_per_payment_limit(engine: PolicyEngine) -> None:
    assert engine.check(inv(amount="500"), chain_id=BASE_SEPOLIA).allowed
    assert not engine.check(inv(amount="500.01"), chain_id=BASE_SEPOLIA).allowed


def test_daily_limit(engine: PolicyEngine) -> None:
    r = engine.check(inv(amount="300"), chain_id=BASE_SEPOLIA, spent_today=Decimal("800"))
    assert not r.allowed
    assert "daily" in r.summary()


def test_all_reasons_reported(engine: PolicyEngine) -> None:
    r = engine.check(inv(currency="EUR", amount="9999", payee="x"), chain_id=1)
    assert len(r.reasons) == 5


def test_bad_limits() -> None:
    with pytest.raises(ValueError):
        Limits(Decimal(100), Decimal(50))


def test_alias_resolves(engine: PolicyEngine) -> None:
    r = engine.check(inv(payee="acme"), chain_id=BASE_SEPOLIA)
    assert r.allowed and r.to_address == ACME


def test_per_payee_cap(engine: PolicyEngine) -> None:
    r = engine.check(inv(payee="Small Vendor", amount="60"), chain_id=BASE_SEPOLIA)
    assert not r.allowed
    assert "cap" in r.summary()
