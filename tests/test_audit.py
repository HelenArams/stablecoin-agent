import json
from pathlib import Path

from conftest import ACME_INVOICE, Rig, happy_script
from stablecoin_agent.agent import PaymentAgent
from stablecoin_agent.audit import AuditLog
from stablecoin_agent.llm import ScriptedLLM


def test_secrets_are_scrubbed(tmp_path: Path) -> None:
    log = AuditLog(tmp_path / "a.jsonl")
    key = "ab" * 32
    log.event("x", private_key=key, api_key="sk-123", nested={"token": "t"}, text=f"key={key}")
    line = (tmp_path / "a.jsonl").read_text()
    assert key not in line
    assert "sk-123" not in line
    rec = json.loads(line)
    assert rec["private_key"] == "***" and rec["nested"]["token"] == "***"


def test_tx_hash_kept() -> None:
    log = AuditLog()
    log.event("transfer", tx_hash="0x" + "cd" * 32)
    assert log.events[0]["tx_hash"].startswith("0xcdcd")


def test_every_decision_logged(rig: Rig, tmp_path: Path) -> None:
    audit = AuditLog(tmp_path / "audit.jsonl")
    agent = PaymentAgent(
        ScriptedLLM(happy_script()), rig.policy, rig.chain, rig.approver, rig.ledger, audit=audit
    )
    agent.run(ACME_INVOICE)
    kinds = audit.kinds()
    for k in ("run_start", "policy", "approval", "transfer", "recorded", "outcome"):
        assert k in kinds, k
    lines = (tmp_path / "audit.jsonl").read_text().splitlines()
    assert len(lines) == len(kinds)
    assert {json.loads(x)["run"] for x in lines} == {audit.run_id}
