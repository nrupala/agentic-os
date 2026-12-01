"""
OMEGA Tamper-Evident Audit Log
==============================
Append-only JSONL audit log for agentic-OS (README phase 16).

Each record is one JSON line carrying:

- ts: ISO-8601 timestamp of the event.
- actor: who performed the action (for example an API role).
- action: what happened (for example "execute").
- details: a JSON object with event-specific fields.
- prev_hash: the SHA-256 hash of the previous record ("GENESIS"
  for the first record).
- hash: SHA-256 over prev_hash plus the canonical JSON of the
  record's other fields.

Editing, deleting or reordering any record breaks the chain, and
verify_chain() then returns False. The log path comes from the
OMEGA_AUDIT_LOG environment variable, defaulting to
.omega/audit.jsonl under the project root.
"""

import hashlib
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

PROJECT_ROOT = Path(__file__).parent.parent
GENESIS_HASH = "GENESIS"


def default_audit_path() -> Path:
    """Return the audit log path from OMEGA_AUDIT_LOG or the default location."""
    configured = os.getenv("OMEGA_AUDIT_LOG")
    if configured:
        return Path(configured)
    return PROJECT_ROOT / ".omega" / "audit.jsonl"


def _record_hash(prev_hash: str, body: Dict[str, Any]) -> str:
    """Compute a record's SHA-256 hash from its previous hash and body fields."""
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256((prev_hash + canonical).encode("utf-8")).hexdigest()


class AuditLog:
    """Append-only, hash-chained JSONL audit log."""

    def __init__(self, path: Optional[Path] = None):
        """Initialise an AuditLog bound to a path (default: default_audit_path())."""
        self.path = Path(path) if path is not None else default_audit_path()

    def _last_hash(self) -> str:
        """Return the hash of the final record, or GENESIS_HASH when the log is empty."""
        if not self.path.exists():
            return GENESIS_HASH
        last = GENESIS_HASH
        with open(self.path, "r", encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if line:
                    last = json.loads(line).get("hash", GENESIS_HASH)
        return last

    def append(self, actor: str, action: str, details: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Append one record for an actor/action pair and return the stored record.

        The record is chained to the current final record's hash, so
        any later edit to earlier lines is detectable by verify_chain().
        """
        prev_hash = self._last_hash()
        body = {
            "ts": datetime.now().isoformat(),
            "actor": actor,
            "action": action,
            "details": details or {},
            "prev_hash": prev_hash,
        }
        record = dict(body)
        record["hash"] = _record_hash(prev_hash, body)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, sort_keys=True) + "\n")
        return record

    def verify(self) -> bool:
        """Verify this log's hash chain; see verify_chain()."""
        return verify_chain(self.path)


def verify_chain(path: Optional[Path] = None) -> bool:
    """Return True when every record in the log chains to its predecessor.

    Recomputes each record's hash from its stored fields and checks
    both the hash and the prev_hash link. A missing or empty log
    verifies as True (there is nothing to tamper with); a malformed
    or edited line verifies as False.
    """
    log_path = Path(path) if path is not None else default_audit_path()
    if not log_path.exists():
        return True
    prev_hash = GENESIS_HASH
    with open(log_path, "r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                return False
            body = {
                "ts": record.get("ts"),
                "actor": record.get("actor"),
                "action": record.get("action"),
                "details": record.get("details"),
                "prev_hash": record.get("prev_hash"),
            }
            if record.get("prev_hash") != prev_hash:
                return False
            if record.get("hash") != _record_hash(prev_hash, body):
                return False
            prev_hash = record["hash"]
    return True


__all__ = ["AuditLog", "verify_chain", "default_audit_path", "GENESIS_HASH"]
