from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol


class ChainError(RuntimeError):
    pass


@dataclass(frozen=True)
class TxResult:
    tx_hash: str | None  # None for dry runs
    dry_run: bool
    detail: str = ""


class Chain(Protocol):
    """Minimal surface the agent needs. Implementations must not log key material."""

    @property
    def chain_id(self) -> int: ...

    @property
    def sender(self) -> str: ...

    def usdc_balance(self) -> Decimal: ...

    def transfer_usdc(self, to: str, amount: Decimal, *, dry_run: bool) -> TxResult: ...
