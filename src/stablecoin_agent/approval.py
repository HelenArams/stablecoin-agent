"""Human (or not) sign-off before money moves."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol


@dataclass(frozen=True)
class ApprovalRequest:
    invoice_id: str
    payee: str
    to_address: str
    amount: Decimal
    network: str
    dry_run: bool
    due_date: str | None = None

    def summary(self) -> str:
        mode = "DRY RUN" if self.dry_run else "LIVE"
        lines = [
            f"[{mode}] pay invoice {self.invoice_id}",
            f"  payee    {self.payee}",
            f"  to       {self.to_address}",
            f"  amount   {self.amount} USDC",
            f"  network  {self.network}",
        ]
        if self.due_date:
            lines.append(f"  due      {self.due_date}")
        return "\n".join(lines)


@dataclass(frozen=True)
class Decision:
    approved: bool
    by: str


class Approver(Protocol):
    def decide(self, req: ApprovalRequest) -> Decision: ...


class StaticApprover:
    """Always the same answer. For tests and for 'never pay' runs."""

    def __init__(self, approved: bool) -> None:
        self.approved = approved
        self.asked: list[ApprovalRequest] = []

    def decide(self, req: ApprovalRequest) -> Decision:
        self.asked.append(req)
        return Decision(self.approved, "static")
