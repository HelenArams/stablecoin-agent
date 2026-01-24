from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from decimal import Decimal

from ..models import to_base_units
from .base import ChainError, TxResult


@dataclass
class FakeChain:
    """In-memory chain for tests and offline demos."""

    balance: Decimal = Decimal("1000")
    chain_id: int = 84532
    sender: str = "0x000000000000000000000000000000000000f00d"
    sent: list[tuple[str, Decimal]] = field(default_factory=list)
    fail_next: str | None = None

    def usdc_balance(self) -> Decimal:
        return self.balance

    def transfer_usdc(self, to: str, amount: Decimal, *, dry_run: bool) -> TxResult:
        to_base_units(amount)  # same precision check as the real thing
        if amount > self.balance:
            raise ChainError(f"insufficient USDC: have {self.balance}, need {amount}")
        if dry_run:
            return TxResult(None, True, f"would send {amount} USDC to {to}")
        if self.fail_next:
            msg, self.fail_next = self.fail_next, None
            raise ChainError(msg)
        self.balance -= amount
        self.sent.append((to, amount))
        h = hashlib.sha256(f"{len(self.sent)}:{to}:{amount}".encode()).hexdigest()
        return TxResult("0x" + h, False, "fake")
