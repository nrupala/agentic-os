#!/usr/bin/env python3
"""
agentic-OS Quickstart Demo
==========================
Runs a self-contained smoke demo of the subsystems that exist in
this repository, with no LLM or network access:

1. AES-256-GCM phase encryption round trip (engine/omega_phase_encryptor.py)
2. Encrypted phase handoff round trip (engine/zero_knowledge_handoff.py)
3. RBAC role lookup and permission enforcement (security/omega_access.py)
4. Tamper-evident audit log write + chain verification (security/omega_audit.py)

A throwaway random key is generated in-process and exported as
OMEGA_ENCRYPTION_KEY for the demo only; real deployments configure
their own key. Demo data lands under .omega/ in the "quickstart_demo"
project namespace and in a temporary audit file.

Usage:
    python quickstart.py
"""

import base64
import os
import sys
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))


def _demo_encryption() -> bool:
    """Run the encryptor round trip and return True when the plaintext matches."""
    from engine.omega_phase_encryptor import OmegaPhaseEncryptor

    encryptor = OmegaPhaseEncryptor(project="quickstart_demo")
    payload = encryptor.encrypt_string("quickstart demo secret")
    return encryptor.decrypt_string(payload) == "quickstart demo secret"


def _demo_handoff() -> bool:
    """Run the phase handoff write/read round trip and return True on a match."""
    from engine.zero_knowledge_handoff import ZeroKnowledgeHandoff

    handoff = ZeroKnowledgeHandoff(project="quickstart_demo")
    handoff.write_phase("3_planner", {"goal": "quickstart demo"})
    data = handoff.read_phase("3_planner")
    return bool(data) and data.get("goal") == "quickstart demo"


def _demo_rbac() -> bool:
    """Check the RBAC matrix for a demo developer key and return True when it holds."""
    from security.omega_access import Role, enforce, role_for_api_key

    os.environ["AGENTIC_OS_API_KEYS"] = "quickstart-demo-key"
    if role_for_api_key("quickstart-demo-key") != Role.DEVELOPER:
        return False
    if role_for_api_key("not-a-real-key") is not None:
        return False
    enforce(Role.DEVELOPER, "execute")
    try:
        enforce(Role.AUDITOR, "execute")
        return False
    except PermissionError:
        return True


def _demo_audit() -> bool:
    """Write two audit records to a temp log and return True when the chain verifies."""
    from security.omega_audit import AuditLog, verify_chain

    with tempfile.TemporaryDirectory() as tmp:
        log = AuditLog(Path(tmp) / "audit.jsonl")
        log.append(actor="DEVELOPER", action="execute", details={"demo": True})
        log.append(actor="AUDITOR", action="read", details={"demo": True})
        return verify_chain(log.path)


def main() -> int:
    """Run every demo check, print one PASS/FAIL line per check, return the exit code."""
    os.environ.setdefault(
        "OMEGA_ENCRYPTION_KEY",
        base64.b64encode(os.urandom(32)).decode("ascii"),
    )
    checks = [
        ("AES-256-GCM phase encryption", _demo_encryption),
        ("Encrypted phase handoff", _demo_handoff),
        ("RBAC roles and permissions", _demo_rbac),
        ("Tamper-evident audit log", _demo_audit),
    ]
    failed = 0
    for name, check in checks:
        try:
            ok = check()
        except Exception as error:
            ok = False
            print(f"FAIL: {name} ({error})")
        else:
            print(f"{'PASS' if ok else 'FAIL'}: {name}")
        failed += 0 if ok else 1
    print("Quickstart demo: all checks passed" if failed == 0 else f"Quickstart demo: {failed} check(s) failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
