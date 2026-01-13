"""Settings from a YAML file, with a couple of env overrides. Secrets come from env only."""

from __future__ import annotations

import os
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any

import yaml

from .networks import MAINNETS, TESTNETS, Network
from .policy import Limits


@dataclass(frozen=True)
class Settings:
    network: Network
    rpc_url: str
    limits: Limits
    auto_approve_below: Decimal
    address_book: Path
    audit_log: Path
    ledger: Path
    llm_model: str | None

    @classmethod
    def load(cls, path: str | Path, env: dict[str, str] | None = None) -> Settings:
        env = dict(os.environ) if env is None else env
        path = Path(path)
        raw: dict[str, Any] = yaml.safe_load(path.read_text()) or {}
        base = path.parent

        chain_id = int(raw["chain_id"])
        if chain_id in MAINNETS:
            raise ValueError(f"refusing to load config for mainnet chain {chain_id}")
        if chain_id not in TESTNETS:
            raise ValueError(f"chain {chain_id} is not a supported testnet")
        net = TESTNETS[chain_id]
        usdc = raw.get("usdc_address", net.usdc)
        if usdc.lower() != net.usdc.lower():
            raise ValueError(f"usdc_address {usdc} is not the known test USDC on {net.name}")

        lim = raw.get("limits", {})
        limits = Limits(Decimal(str(lim["per_payment"])), Decimal(str(lim["daily"])))
        auto = Decimal(str(lim.get("auto_approve_below", "0")))
        if auto > limits.per_payment:
            raise ValueError("auto_approve_below must not exceed per_payment")

        return cls(
            network=net,
            rpc_url=env.get("RPC_URL") or raw.get("rpc_url", ""),
            limits=limits,
            auto_approve_below=auto,
            address_book=base / raw.get("address_book", "addressbook.yaml"),
            audit_log=base / raw.get("audit_log", "var/audit.jsonl"),
            ledger=base / raw.get("ledger", "var/payments.jsonl"),
            llm_model=env.get("LLM_MODEL") or raw.get("llm_model"),
        )
