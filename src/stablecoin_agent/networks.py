"""Chain ids we know about. Only testnets are ever payable."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Network:
    name: str
    chain_id: int
    usdc: str  # Circle's test USDC deployment
    explorer: str


TESTNETS: dict[int, Network] = {
    84532: Network(
        "base-sepolia",
        84532,
        "0x036CbD53842c5426634e7929541eC2318f3dCF7e",
        "https://sepolia.basescan.org",
    ),
    11155111: Network(
        "sepolia",
        11155111,
        "0x1c7D4B196Cb0C7B01d743Fbc6116a902379C7238",
        "https://sepolia.etherscan.io",
    ),
}

# Not exhaustive, just the ones someone might paste into a config by accident.
MAINNETS: dict[int, str] = {
    1: "ethereum",
    10: "optimism",
    56: "bnb",
    137: "polygon",
    8453: "base",
    42161: "arbitrum",
    43114: "avalanche",
}


def by_name(name: str) -> Network:
    for net in TESTNETS.values():
        if net.name == name:
            return net
    raise KeyError(f"unknown or non-test network: {name}")
