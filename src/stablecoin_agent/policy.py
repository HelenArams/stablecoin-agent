"""Hard payment rules. Plain code on purpose: the model never gets a vote here."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal

from .addressbook import AddressBook
from .ledger import Ledger
from .models import Invoice, same_address
from .networks import MAINNETS, TESTNETS

ALLOWED_CURRENCY = "USDC"


@dataclass(frozen=True)
class Limits:
    per_payment: Decimal
    daily: Decimal

    def __post_init__(self) -> None:
        if self.per_payment <= 0 or self.daily <= 0:
            raise ValueError("limits must be positive")
        if self.per_payment > self.daily:
            raise ValueError("per-payment limit above daily limit")


@dataclass
class PolicyResult:
    allowed: bool
    reasons: list[str] = field(default_factory=list)
    to_address: str | None = None  # always from the allowlist, never from the invoice

    def summary(self) -> str:
        return "allowed" if self.allowed else "blocked: " + "; ".join(self.reasons)


class PolicyEngine:
    def __init__(
        self,
        limits: Limits,
        book: AddressBook,
        ledger: Ledger,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self.limits = limits
        self.book = book
        self.ledger = ledger
        self.clock = clock

    def check(
        self,
        invoice: Invoice,
        *,
        chain_id: int,
        fingerprint: str,
    ) -> PolicyResult:
        reasons: list[str] = []
        spent_today = self.ledger.spent_on(self.clock().astimezone(UTC).date())

        if chain_id in MAINNETS:
            reasons.append(f"chain {chain_id} ({MAINNETS[chain_id]}) is a mainnet")
        elif chain_id not in TESTNETS:
            reasons.append(f"chain {chain_id} is not an allowed testnet")

        if invoice.currency != ALLOWED_CURRENCY:
            reasons.append(f"currency {invoice.currency} not supported, only {ALLOWED_CURRENCY}")

        if invoice.amount > self.limits.per_payment:
            reasons.append(
                f"amount {invoice.amount} over per-payment limit {self.limits.per_payment}"
            )
        if spent_today + invoice.amount > self.limits.daily:
            reasons.append(
                f"daily limit {self.limits.daily} would be exceeded "
                f"(spent {spent_today}, this {invoice.amount})"
            )

        to_address = None
        payee = self.book.lookup(invoice.payee)
        if payee is None:
            reasons.append(f"payee {invoice.payee!r} is not in the address book")
        else:
            to_address = payee.address
            # EIP-55 checksum casing is cosmetic, compare the bytes
            if invoice.payee_address is not None and not same_address(
                invoice.payee_address, payee.address
            ):
                reasons.append(
                    f"invoice address {invoice.payee_address} does not match address book for "
                    f"{payee.name!r}"
                )
            if payee.max_per_payment is not None and invoice.amount > payee.max_per_payment:
                reasons.append(f"amount over {payee.name!r} cap of {payee.max_per_payment}")

        dup = self.ledger.duplicate_of(invoice.invoice_id, invoice.payee, fingerprint)
        if dup is not None:
            reasons.append(
                f"duplicate: invoice {dup.invoice_id} already paid at {dup.at:%Y-%m-%d %H:%M} "
                f"(tx {dup.tx_hash})"
            )

        if reasons:
            return PolicyResult(False, reasons)
        return PolicyResult(True, [], to_address)
