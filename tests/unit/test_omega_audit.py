"""Unit tests for security/omega_audit.py tamper-evident logging."""

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from security.omega_audit import AuditLog, verify_chain


def _write_log(tmp_path):
    """Write a three-record audit log into tmp_path and return its path."""
    log = AuditLog(tmp_path / "audit.jsonl")
    log.append(actor="DEVELOPER", action="execute", details={"execution_id": "exec_1"})
    log.append(actor="DEVELOPER", action="validate", details={"execution_id": "exec_1"})
    log.append(actor="AUDITOR", action="read", details={"execution_id": "exec_1"})
    return log.path


def test_chain_verifies_on_clean_log(tmp_path):
    """A freshly written hash-chained log verifies."""
    path = _write_log(tmp_path)
    assert verify_chain(path) is True
    assert AuditLog(path).verify() is True


def test_records_carry_hash_links(tmp_path):
    """Each record links to the previous record's hash, starting from GENESIS."""
    path = _write_log(tmp_path)
    records = [json.loads(line) for line in path.read_text().splitlines()]
    assert records[0]["prev_hash"] == "GENESIS"
    assert records[1]["prev_hash"] == records[0]["hash"]
    assert records[2]["prev_hash"] == records[1]["hash"]


def test_chain_fails_after_record_tampered(tmp_path):
    """Editing one record's details breaks chain verification."""
    path = _write_log(tmp_path)
    lines = path.read_text().splitlines()
    record = json.loads(lines[1])
    record["details"] = {"execution_id": "exec_FORGED"}
    lines[1] = json.dumps(record, sort_keys=True)
    path.write_text("\n".join(lines) + "\n")
    assert verify_chain(path) is False


def test_chain_fails_after_record_deleted(tmp_path):
    """Deleting a middle record breaks chain verification."""
    path = _write_log(tmp_path)
    lines = path.read_text().splitlines()
    del lines[1]
    path.write_text("\n".join(lines) + "\n")
    assert verify_chain(path) is False


def test_verify_missing_or_empty_log(tmp_path):
    """A missing or empty log verifies (nothing exists to tamper with)."""
    assert verify_chain(tmp_path / "absent.jsonl") is True
    empty = tmp_path / "empty.jsonl"
    empty.write_text("")
    assert verify_chain(empty) is True
