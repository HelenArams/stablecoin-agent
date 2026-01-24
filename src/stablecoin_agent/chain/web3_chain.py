"""ERC-20 USDC transfers via web3.py. Testnets only, dry-run unless told otherwise."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from decimal import Decimal
from typing import Any

from web3 import Web3

from ..models import USDC_DECIMALS, to_base_units
from ..networks import TESTNETS
from .base import ChainError, TxResult

log = logging.getLogger(__name__)

# just the two functions we call
ERC20_ABI: list[dict[str, Any]] = [
    {
        "name": "transfer",
        "type": "function",
        "stateMutability": "nonpayable",
        "inputs": [{"name": "to", "type": "address"}, {"name": "value", "type": "uint256"}],
        "outputs": [{"name": "", "type": "bool"}],
    },
    {
        "name": "balanceOf",
        "type": "function",
        "stateMutability": "view",
        "inputs": [{"name": "owner", "type": "address"}],
        "outputs": [{"name": "", "type": "uint256"}],
    },
]


class Web3Chain:
    def __init__(
        self,
        w3: Any,
        usdc_address: str,
        *,
        private_key: str | None = None,
        sender: str | None = None,
        receipt_timeout: float = 120,
    ) -> None:
        actual = int(w3.eth.chain_id)
        if actual not in TESTNETS:
            # belt and braces: config is already checked, but the RPC is what really counts
            raise ChainError(f"RPC reports chain {actual}, which is not an allowed testnet")
        self._w3 = w3
        self._chain_id = actual
        self._usdc = w3.eth.contract(address=Web3.to_checksum_address(usdc_address), abi=ERC20_ABI)
        self._account = w3.eth.account.from_key(private_key) if private_key else None
        if self._account is not None:
            self._sender: str = self._account.address
        elif sender:
            self._sender = Web3.to_checksum_address(sender)
        else:
            raise ChainError("need PAYER_PRIVATE_KEY (or PAYER_ADDRESS for dry runs)")
        self._timeout = receipt_timeout

    def __repr__(self) -> str:  # keep the account object out of any repr/traceback
        return f"Web3Chain(chain_id={self._chain_id}, sender={self._sender})"

    @classmethod
    def from_env(cls, rpc_url: str, usdc_address: str, env: Mapping[str, str]) -> Web3Chain:
        if not rpc_url:
            raise ChainError("no rpc_url configured (set RPC_URL)")
        w3 = Web3(Web3.HTTPProvider(rpc_url, request_kwargs={"timeout": 20}))
        return cls(
            w3,
            usdc_address,
            private_key=env.get("PAYER_PRIVATE_KEY") or None,
            sender=env.get("PAYER_ADDRESS") or None,
        )

    @property
    def chain_id(self) -> int:
        return self._chain_id

    @property
    def sender(self) -> str:
        return self._sender

    def usdc_balance(self) -> Decimal:
        raw = int(self._usdc.functions.balanceOf(self._sender).call())
        return Decimal(raw).scaleb(-USDC_DECIMALS)

    def transfer_usdc(self, to: str, amount: Decimal, *, dry_run: bool) -> TxResult:
        units = to_base_units(amount)
        to = Web3.to_checksum_address(to)
        if self.usdc_balance() < amount:
            raise ChainError(f"insufficient USDC on {self._sender}")

        fn = self._usdc.functions.transfer(to, units)
        try:
            # build_transaction runs eth_estimateGas, so a dry run still catches reverts
            tx = fn.build_transaction(
                {
                    "from": self._sender,
                    "chainId": self._chain_id,
                    "nonce": self._w3.eth.get_transaction_count(self._sender, "pending"),
                }
            )
        except Exception as e:
            raise ChainError(f"could not build transfer: {e}") from e

        if dry_run:
            return TxResult(None, True, f"gas estimate {tx.get('gas')}, nonce {tx.get('nonce')}")
        if self._account is None:
            raise ChainError("no signing key loaded, cannot send")

        signed = self._account.sign_transaction(tx)
        tx_hash = self._w3.eth.send_raw_transaction(signed.raw_transaction)
        log.info("sent %s USDC to %s, tx %s", amount, to, tx_hash.hex())
        receipt = self._w3.eth.wait_for_transaction_receipt(tx_hash, timeout=self._timeout)
        if receipt["status"] != 1:
            raise ChainError(f"transfer reverted in tx 0x{tx_hash.hex()}")
        return TxResult(
            "0x" + tx_hash.hex().removeprefix("0x"), False, f"block {receipt['blockNumber']}"
        )
