"""Typed shapes that flow between the LLM, the policy engine and the chain layer."""

from __future__ import annotations

import hashlib
import re
from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator

ADDRESS_RE = re.compile(r"^0x[0-9a-fA-F]{40}$")
USDC_DECIMALS = 6


class Invoice(BaseModel):
    """What the LLM is allowed to tell us about an invoice. Nothing more."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    invoice_id: str = Field(min_length=1, max_length=64)
    payee: str = Field(min_length=1, max_length=120, description="payee name as written")
    payee_address: str | None = Field(default=None, description="0x address if printed")
    amount: Decimal = Field(gt=0, max_digits=18, decimal_places=USDC_DECIMALS)
    currency: str = Field(min_length=2, max_length=10)
    due_date: date | None = None

    @field_validator("currency")
    @classmethod
    def _upper(cls, v: str) -> str:
        return v.strip().upper()

    @field_validator("invoice_id", "payee")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("must not be blank")
        return v

    @field_validator("payee_address")
    @classmethod
    def _addr(cls, v: str | None) -> str | None:
        if v is None or v.strip() == "":
            return None
        v = v.strip()
        if not ADDRESS_RE.match(v):
            raise ValueError(f"not an EVM address: {v!r}")
        return v


def same_address(a: str, b: str) -> bool:
    return a.lower() == b.lower()


def to_base_units(amount: Decimal) -> int:
    """USDC has 6 decimals. Refuse anything that would need rounding."""
    scaled = amount * (10**USDC_DECIMALS)
    if scaled != scaled.to_integral_value():
        raise ValueError(f"{amount} has more than {USDC_DECIMALS} decimals")
    return int(scaled)


def text_fingerprint(text: str) -> str:
    """Hash of the invoice source, whitespace-normalised, for duplicate detection."""
    normalised = " ".join(text.split()).lower()
    return hashlib.sha256(normalised.encode()).hexdigest()
