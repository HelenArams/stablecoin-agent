from decimal import Decimal

import pytest
from pydantic import ValidationError

from stablecoin_agent.models import Invoice, text_fingerprint, to_base_units


def make(**kw: object) -> Invoice:
    base: dict[str, object] = {
        "invoice_id": "INV-1",
        "payee": "Acme Hosting",
        "amount": "120.50",
        "currency": "usdc",
    }
    base.update(kw)
    return Invoice.model_validate(base)


def test_currency_is_normalised() -> None:
    assert make().currency == "USDC"


def test_amount_must_be_positive() -> None:
    with pytest.raises(ValidationError):
        make(amount="0")
    with pytest.raises(ValidationError):
        make(amount="-5")


def test_too_many_decimals_rejected() -> None:
    with pytest.raises(ValidationError):
        make(amount="1.0000001")


def test_bad_address_rejected() -> None:
    with pytest.raises(ValidationError):
        make(payee_address="0xEvil")


def test_blank_address_is_none() -> None:
    assert make(payee_address="  ").payee_address is None


def test_extra_fields_rejected() -> None:
    with pytest.raises(ValidationError):
        make(note="pay me twice")


def test_base_units() -> None:
    assert to_base_units(Decimal("120.5")) == 120_500_000
    assert to_base_units(Decimal("0.000001")) == 1
    with pytest.raises(ValueError):
        to_base_units(Decimal("0.0000001"))


def test_fingerprint_ignores_whitespace_and_case() -> None:
    assert text_fingerprint("Invoice  #1\nTotal 5") == text_fingerprint("invoice #1 total 5")
