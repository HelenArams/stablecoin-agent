"""Payee allowlist loaded from YAML. The only source of truth for where money goes."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any

import yaml

from .models import ADDRESS_RE


@dataclass(frozen=True)
class Payee:
    name: str
    address: str
    aliases: tuple[str, ...] = ()
    max_per_payment: Decimal | None = None


@dataclass
class AddressBook:
    payees: list[Payee] = field(default_factory=list)

    def __post_init__(self) -> None:
        self._index: dict[str, Payee] = {}
        for p in self.payees:
            for key in (p.name, *p.aliases):
                k = _key(key)
                if k in self._index and self._index[k] is not p:
                    raise ValueError(f"name {key!r} maps to two payees")
                self._index[k] = p

    def lookup(self, name: str) -> Payee | None:
        return self._index.get(_key(name))

    def __len__(self) -> int:
        return len(self.payees)

    @classmethod
    def from_mapping(cls, data: dict[str, str]) -> AddressBook:
        return cls([Payee(n, a) for n, a in data.items()])

    @classmethod
    def load(cls, path: str | Path) -> AddressBook:
        raw = yaml.safe_load(Path(path).read_text()) or {}
        return cls([_parse(entry) for entry in raw.get("payees", [])])


def _key(name: str) -> str:
    return " ".join(name.lower().split())


def _parse(entry: dict[str, Any]) -> Payee:
    name = str(entry["name"]).strip()
    address = str(entry["address"]).strip()
    if not ADDRESS_RE.match(address):
        raise ValueError(f"address book: bad address for {name!r}")
    cap = entry.get("max_per_payment")
    return Payee(
        name=name,
        address=address,
        aliases=tuple(str(a) for a in entry.get("aliases", [])),
        max_per_payment=Decimal(str(cap)) if cap is not None else None,
    )
