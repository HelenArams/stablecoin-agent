from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

import pytest

from stablecoin_agent.addressbook import AddressBook, Payee
from stablecoin_agent.agent import PaymentAgent
from stablecoin_agent.approval import StaticApprover
from stablecoin_agent.chain import FakeChain
from stablecoin_agent.ledger import Ledger
from stablecoin_agent.llm import ScriptedLLM, ToolCall, call
from stablecoin_agent.policy import Limits, PolicyEngine

ACME = "0x5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAed"

ACME_INVOICE = """\
ACME HOSTING INC.
Invoice INV-2026-0042
Date: 2026-01-20   Due: 2026-02-19

Dedicated server, January        120.00
Backup storage 500 GB             30.00
-----------------------------------------
Total due                        150.00 USDC

Pay to wallet 0x5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAed (Base Sepolia)
"""

ACME_FIELDS = {
    "invoice_id": "INV-2026-0042",
    "payee": "Acme Hosting Inc.",
    "payee_address": ACME,
    "amount": "150.00",
    "currency": "USDC",
    "due_date": "2026-02-19",
}


def happy_script(**overrides: object) -> list[ToolCall | str]:
    fields = {**ACME_FIELDS, **overrides}
    return [
        call("submit_invoice", **fields),
        call("check_policy"),
        call("request_approval"),
        call("send_usdc"),
        call("record_payment", note="hosting jan"),
        "Paid.",
    ]


@dataclass
class Rig:
    chain: FakeChain
    ledger: Ledger
    approver: StaticApprover
    policy: PolicyEngine

    def agent(self, steps: list[ToolCall | str], *, dry_run: bool = False) -> PaymentAgent:
        self.llm = ScriptedLLM(steps)
        return PaymentAgent(
            self.llm, self.policy, self.chain, self.approver, self.ledger, dry_run=dry_run
        )


@pytest.fixture
def rig() -> Rig:
    book = AddressBook(
        [
            Payee("Acme Hosting", ACME, aliases=("Acme Hosting Inc.",)),
            Payee("Northwind Design", "0xfB6916095ca1df60bB79Ce92cE3Ea74c37c5d359"),
        ]
    )
    ledger = Ledger()
    return Rig(
        chain=FakeChain(),
        ledger=ledger,
        approver=StaticApprover(True),
        policy=PolicyEngine(Limits(Decimal(500), Decimal(1000)), book, ledger),
    )
