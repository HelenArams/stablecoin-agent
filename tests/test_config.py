from decimal import Decimal
from pathlib import Path

import pytest

from stablecoin_agent.addressbook import AddressBook
from stablecoin_agent.config import Settings

EXAMPLES = Path(__file__).parent.parent / "examples"


def test_example_config_loads() -> None:
    s = Settings.load(EXAMPLES / "config.yaml", env={})
    assert s.network.chain_id == 84532
    assert s.limits.per_payment == Decimal(500)
    assert s.auto_approve_below == Decimal(25)
    assert s.address_book.exists()
    assert s.llm_model is None


def test_env_overrides() -> None:
    s = Settings.load(
        EXAMPLES / "config.yaml", env={"RPC_URL": "http://localhost:8545", "LLM_MODEL": "m-1"}
    )
    assert s.rpc_url == "http://localhost:8545"
    assert s.llm_model == "m-1"


def write(tmp_path: Path, body: str) -> Path:
    p = tmp_path / "c.yaml"
    p.write_text(body)
    return p


def test_mainnet_config_refused(tmp_path: Path) -> None:
    p = write(tmp_path, "chain_id: 8453\nlimits: {per_payment: 1, daily: 2}\n")
    with pytest.raises(ValueError, match="mainnet"):
        Settings.load(p, env={})


def test_wrong_usdc_contract_refused(tmp_path: Path) -> None:
    p = write(
        tmp_path,
        "chain_id: 84532\nusdc_address: '0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913'\n"
        "limits: {per_payment: 1, daily: 2}\n",
    )
    with pytest.raises(ValueError, match="test USDC"):
        Settings.load(p, env={})


def test_example_address_book() -> None:
    book = AddressBook.load(EXAMPLES / "addressbook.yaml")
    assert len(book) == 3
    p = book.lookup("acme  hosting inc.")
    assert p is not None and p.name == "Acme Hosting"
    nw = book.lookup("Northwind Design")
    assert nw is not None and nw.max_per_payment == Decimal(200)


def test_duplicate_alias_rejected(tmp_path: Path) -> None:
    p = tmp_path / "b.yaml"
    p.write_text(
        "payees:\n"
        "  - {name: A, address: '0x5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAed'}\n"
        "  - {name: B, aliases: [a], address: '0xfB6916095ca1df60bB79Ce92cE3Ea74c37c5d359'}\n"
    )
    with pytest.raises(ValueError, match="two payees"):
        AddressBook.load(p)
