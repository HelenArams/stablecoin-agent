"""JSONL audit trail: one line per decision, append-only."""

from __future__ import annotations

import json
import re
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

_SECRET_KEYS = re.compile(r"(private|secret|api)_?key|token|password", re.I)
# a bare 32-byte hex string is most likely a key; tx hashes are logged under known fields
_HEX32 = re.compile(r"\b(0x)?[0-9a-fA-F]{64}\b")
_HASH_FIELDS = {"tx_hash", "fingerprint"}


def _scrub(value: Any, key: str = "") -> Any:
    if key and _SECRET_KEYS.search(key):
        return "***"
    if isinstance(value, dict):
        return {k: _scrub(v, k) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_scrub(v) for v in value]
    if isinstance(value, str) and key not in _HASH_FIELDS:
        return _HEX32.sub("***", value)
    return value


class AuditLog:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path
        self.run_id = uuid.uuid4().hex[:12]
        self.events: list[dict[str, Any]] = []

    def event(self, kind: str, **fields: Any) -> None:
        rec = {
            "ts": datetime.now(UTC).isoformat(timespec="milliseconds"),
            "run": self.run_id,
            "event": kind,
            **_scrub(fields),
        }
        self.events.append(rec)
        if self.path is not None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a") as f:
                f.write(json.dumps(rec, default=str) + "\n")

    def kinds(self) -> list[str]:
        return [e["event"] for e in self.events]
