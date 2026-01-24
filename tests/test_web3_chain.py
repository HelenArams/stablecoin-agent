"""No network here: the web3 object is a stub, we only check the guard rails."""

from decimal import Decimal
from typing import Any
from unittest.mock import MagicMock

import pytest

pytest.importorskip("web3")

from stablecoin_agent.chain.base import ChainError
from stablecoin_agent.chain.web3_chain import Web3Chain

USDC = "0x036CbD53842c5426634e7929541eC2318f3dCF7e"
# anvil/hardhat default account #0 -- a public test key, never funded on a real chain
TEST_KEY = "0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80"


def stub_w3(chain_id: int) -> Any:
    w3 = MagicMock()
    w3.eth.chain_id = chain_id
    from eth_account import Account

    w3.eth.account = Account
    return w3


@pytest.mark.parametrize("chain_id", [1, 8453])
def test_mainnet_rpc_refused(chain_id: int) -> None:
    with pytest.raises(ChainError, match="not an allowed testnet"):
        Web3Chain(stub_w3(chain_id), USDC, private_key=TEST_KEY)


def test_needs_key_or_address() -> None:
    with pytest.raises(ChainError, match="PAYER_PRIVATE_KEY"):
        Web3Chain(stub_w3(84532), USDC)


def test_key_never_in_repr() -> None:
    c = Web3Chain(stub_w3(84532), USDC, private_key=TEST_KEY)
    assert c.sender == "0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266"
    assert TEST_KEY[2:] not in repr(c)
    assert TEST_KEY[2:] not in repr(vars(c))


def test_dry_run_estimates_but_does_not_send() -> None:
    w3 = stub_w3(84532)
    c = Web3Chain(w3, USDC, sender="0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266")
    contract = w3.eth.contract.return_value
    contract.functions.balanceOf.return_value.call.return_value = 50_000_000
    contract.functions.transfer.return_value.build_transaction.return_value = {
        "gas": 52000,
        "nonce": 3,
    }
    r = c.transfer_usdc("0x5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAed", Decimal(10), dry_run=True)
    assert r.dry_run and r.tx_hash is None
    assert "52000" in r.detail
    w3.eth.send_raw_transaction.assert_not_called()
