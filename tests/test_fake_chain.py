from decimal import Decimal

import pytest

from stablecoin_agent.chain import Chain, ChainError, FakeChain

TO = "0x5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAed"


def test_satisfies_protocol() -> None:
    c: Chain = FakeChain()
    assert c.chain_id == 84532


def test_dry_run_moves_nothing() -> None:
    c = FakeChain()
    r = c.transfer_usdc(TO, Decimal("10"), dry_run=True)
    assert r.dry_run and r.tx_hash is None
    assert c.sent == [] and c.balance == Decimal("1000")


def test_send() -> None:
    c = FakeChain()
    r = c.transfer_usdc(TO, Decimal("10.5"), dry_run=False)
    assert r.tx_hash is not None and r.tx_hash.startswith("0x")
    assert c.balance == Decimal("989.5")
    assert c.sent == [(TO, Decimal("10.5"))]


def test_insufficient_balance() -> None:
    with pytest.raises(ChainError, match="insufficient"):
        FakeChain(balance=Decimal(1)).transfer_usdc(TO, Decimal(2), dry_run=True)


def test_injected_failure_is_one_shot() -> None:
    c = FakeChain(fail_next="nonce too low")
    with pytest.raises(ChainError, match="nonce"):
        c.transfer_usdc(TO, Decimal(1), dry_run=False)
    c.transfer_usdc(TO, Decimal(1), dry_run=False)
    assert len(c.sent) == 1
