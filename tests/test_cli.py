import json
from pathlib import Path

import pytest

from stablecoin_agent.cli import main

EXAMPLES = Path(__file__).parent.parent / "examples"


@pytest.fixture
def config(tmp_path: Path) -> Path:
    cfg = tmp_path / "config.yaml"
    cfg.write_text(
        "chain_id: 84532\n"
        "limits: {per_payment: 500, daily: 1500, auto_approve_below: 25}\n"
        f"address_book: {EXAMPLES / 'addressbook.yaml'}\n"
        "audit_log: audit.jsonl\n"
        "ledger: payments.jsonl\n"
    )
    return cfg


def run(config: Path, *args: str) -> int:
    return main(["pay", *args, "--config", str(config), "--offline", "--fake-chain"])


def test_dry_run_is_default(
    config: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("builtins.input", lambda _: "y")
    assert run(config, str(EXAMPLES / "invoice-acme.txt")) == 0
    out = capsys.readouterr().out
    assert "dry run" in out and "[DRY RUN]" in out
    assert "status:   dry_run" in out
    [rec] = [json.loads(x) for x in (config.parent / "payments.jsonl").read_text().splitlines()]
    assert rec["dry_run"] is True


def test_operator_says_no(config: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("builtins.input", lambda _: "")
    assert run(config, str(EXAMPLES / "invoice-acme.txt"), "--send") == 1
    assert not (config.parent / "payments.jsonl").exists()


def test_auto_only_below_threshold(config: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    asked: list[str] = []

    def fake_input(prompt: str) -> str:
        asked.append(prompt)
        return "n"

    monkeypatch.setattr("builtins.input", fake_input)
    assert run(config, str(EXAMPLES / "invoice-northwind.txt"), "--auto", "--send") == 0
    assert asked == []
    assert run(config, str(EXAMPLES / "invoice-acme.txt"), "--auto", "--send") == 1
    assert len(asked) == 1


def test_paying_twice_is_blocked(
    config: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("builtins.input", lambda _: "y")
    assert run(config, str(EXAMPLES / "invoice-acme.txt"), "--send") == 0
    assert run(config, str(EXAMPLES / "invoice-acme.txt"), "--send") == 1
    assert "duplicate" in capsys.readouterr().out


def test_missing_model_is_a_clean_error(
    config: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    pytest.importorskip("anthropic")
    monkeypatch.delenv("LLM_MODEL", raising=False)
    rc = main(["pay", str(EXAMPLES / "invoice-acme.txt"), "--config", str(config), "--fake-chain"])
    assert rc == 2
    assert "LLM_MODEL" in capsys.readouterr().err
