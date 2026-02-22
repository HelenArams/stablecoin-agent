"""stablecoin-agent pay <invoice> [--send] [--auto]"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from pathlib import Path

from .addressbook import AddressBook
from .agent import Outcome, PaymentAgent
from .approval import Approver, AutoApprover, StaticApprover, TerminalApprover
from .audit import AuditLog
from .chain import Chain, FakeChain
from .config import Settings
from .documents import read_invoice
from .ledger import Ledger
from .llm import LLM
from .policy import PolicyEngine

DEFAULT_CONFIG = "examples/config.yaml"
EXIT = {"paid": 0, "dry_run": 0, "blocked": 1, "declined": 1}


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="stablecoin-agent")
    sub = p.add_subparsers(dest="cmd", required=True)
    pay = sub.add_parser("pay", help="read an invoice and pay it (dry run by default)")
    pay.add_argument("invoice", type=Path)
    pay.add_argument(
        "--config", type=Path, default=Path(os.environ.get("SA_CONFIG", DEFAULT_CONFIG))
    )
    mode = pay.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", dest="send", action="store_false", help="default")
    mode.add_argument("--send", dest="send", action="store_true", help="broadcast for real")
    pay.set_defaults(send=False)
    pay.add_argument("--auto", action="store_true", help="skip the prompt below auto_approve_below")
    pay.add_argument("--no", action="store_true", help="decline everything (policy check only)")
    pay.add_argument("--fake-chain", action="store_true", help="in-memory chain, no RPC")
    pay.add_argument("--offline", action="store_true", help="regex extractor instead of the LLM")
    pay.add_argument("-v", "--verbose", action="store_true")
    return p


def make_llm(settings: Settings, offline: bool) -> LLM:
    if offline:
        from .llm.offline import OfflineLLM

        return OfflineLLM()
    from .llm.anthropic_llm import AnthropicLLM

    return AnthropicLLM(settings.llm_model)


def make_chain(settings: Settings, fake: bool) -> Chain:
    if fake:
        return FakeChain(chain_id=settings.network.chain_id)
    from .chain.web3_chain import Web3Chain

    return Web3Chain.from_env(settings.rpc_url, settings.network.usdc, os.environ)


def make_approver(settings: Settings, auto: bool, decline: bool) -> Approver:
    if decline:
        return StaticApprover(False)
    human = TerminalApprover()
    return AutoApprover(settings.auto_approve_below, human) if auto else human


def report(out: Outcome, settings: Settings) -> None:
    inv = out.invoice
    print()
    print(f"status:   {out.status}")
    if inv is not None:
        print(f"invoice:  {inv.invoice_id} from {inv.payee}, {inv.amount} {inv.currency}")
    if out.to_address:
        print(f"to:       {out.to_address}")
    for r in out.reasons:
        print(f"reason:   {r}")
    if out.tx_hash:
        print(f"tx:       {settings.network.explorer}/tx/{out.tx_hash}")
    if out.final_text:
        print(f"model:    {out.final_text}")


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO if args.verbose else logging.WARNING)

    try:
        settings = Settings.load(args.config)
        text = read_invoice(args.invoice)
        book = AddressBook.load(settings.address_book)
        ledger = Ledger(settings.ledger)
        llm = make_llm(settings, args.offline)
        chain = make_chain(settings, args.fake_chain)
    except Exception as e:  # config problems: say what and stop, no traceback
        print(f"error: {e}", file=sys.stderr)
        return 2

    agent = PaymentAgent(
        llm,
        PolicyEngine(settings.limits, book, ledger),
        chain,
        make_approver(settings, args.auto, args.no),
        ledger,
        dry_run=not args.send,
        audit=AuditLog(settings.audit_log),
    )
    mode = "LIVE" if args.send else "dry run"
    print(f"{settings.network.name} ({chain.chain_id}), {mode}, payer {chain.sender}")
    out = agent.run(text)
    report(out, settings)
    return EXIT.get(out.status, 2)


if __name__ == "__main__":
    raise SystemExit(main())
