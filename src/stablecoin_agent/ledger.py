"""Append-only record of payments. Drives idempotency and the daily limit."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

from pydantic import BaseModel, ConfigDict


class PaymentRecord(BaseModel):
    model_config = ConfigDict(frozen=True)

    invoice_id: str
    payee: str
    to_address: str
    amount: Decimal
    chain_id: int
    fingerprint: str
    tx_hash: str | None
    dry_run: bool
    at: datetime


class Ledger:
    """JSONL file if a path is given, memory only otherwise (tests)."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path
        self._records: list[PaymentRecord] = []
        if path is not None and path.exists():
            with path.open() as f:
                for line in f:
                    if line.strip():
                        self._records.append(PaymentRecord.model_validate_json(line))

    def append(self, rec: PaymentRecord) -> None:
        if self.path is not None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a") as f:
                f.write(rec.model_dump_json() + "\n")
        self._records.append(rec)

    def records(self) -> list[PaymentRecord]:
        return list(self._records)

    def _real(self) -> list[PaymentRecord]:
        # dry runs are kept for the record but never count as "paid"
        return [r for r in self._records if not r.dry_run]

    def duplicate_of(self, invoice_id: str, payee: str, fingerprint: str) -> PaymentRecord | None:
        key = (invoice_id.strip().lower(), payee.strip().lower())
        for r in self._real():
            if (r.invoice_id.lower(), r.payee.lower()) == key or r.fingerprint == fingerprint:
                return r
        return None

    def spent_on(self, day: date) -> Decimal:
        return sum(
            (r.amount for r in self._real() if r.at.astimezone(UTC).date() == day),
            start=Decimal(0),
        )
