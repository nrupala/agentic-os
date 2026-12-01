"""Unit tests for the fail-closed encryption arrangement.

Covers engine/omega_phase_encryptor.py (OmegaPhaseEncryptor) and
engine/zero_knowledge_handoff.py (ZeroKnowledgeHandoff): keys come
from OMEGA_ENCRYPTION_KEY, no key is hard-coded or auto-created,
and calls fail closed when no key is configured.
"""

import base64
import os
import sys
import uuid
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "engine"))

pytest.importorskip("cryptography")

from engine.omega_phase_encryptor import (
    EncryptionKeyError,
    OmegaPhaseEncryptor,
)
from engine.zero_knowledge_handoff import ZeroKnowledgeHandoff

TEST_KEY_B64 = base64.b64encode(bytes(range(32))).decode("ascii")


def _project() -> str:
    """Return a unique encryptor project name so tests never share key files."""
    return f"pytest_{uuid.uuid4().hex[:12]}"


def test_round_trip_with_env_key(monkeypatch):
    """Encrypt/decrypt round trip works with the env-configured key."""
    monkeypatch.setenv("OMEGA_ENCRYPTION_KEY", TEST_KEY_B64)
    encryptor = OmegaPhaseEncryptor(project=_project())
    payload = encryptor.encrypt_string("phase output")
    assert encryptor.decrypt_string(payload) == "phase output"


def test_no_key_configured_fails_closed(monkeypatch):
    """With no env key and no legacy key file, encryption raises and writes nothing."""
    monkeypatch.delenv("OMEGA_ENCRYPTION_KEY", raising=False)
    encryptor = OmegaPhaseEncryptor(project=_project())
    with pytest.raises(EncryptionKeyError):
        encryptor.encrypt_string("must never be stored in plaintext")
    assert list(encryptor.omega_dir.glob("*.enc")) == []


def test_malformed_env_key_rejected(monkeypatch):
    """A set but malformed OMEGA_ENCRYPTION_KEY raises instead of being ignored."""
    monkeypatch.setenv("OMEGA_ENCRYPTION_KEY", "not-base64!!")
    with pytest.raises(EncryptionKeyError):
        OmegaPhaseEncryptor(project=_project())
    monkeypatch.setenv("OMEGA_ENCRYPTION_KEY", base64.b64encode(b"short").decode())
    with pytest.raises(EncryptionKeyError):
        OmegaPhaseEncryptor(project=_project())


def test_legacy_phase_key_file_still_decrypts(monkeypatch):
    """Data written under the old salt+derived-key phase.key layout stays readable.

    Reproduces the old arrangement exactly: PBKDF2HMAC-SHA256 with
    480,000 iterations deriving a key from the old hard-coded
    passphrase, stored on disk as salt followed by the derived key.
    """
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

    monkeypatch.delenv("OMEGA_ENCRYPTION_KEY", raising=False)
    project = _project()
    omega_dir = PROJECT_ROOT / ".omega" / "encryptions" / project
    omega_dir.mkdir(parents=True, exist_ok=True)
    salt = os.urandom(32)
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=480000)
    legacy_key = kdf.derive(b"omga-zero-knowledge")
    (omega_dir / "phase.key").write_bytes(salt + legacy_key)

    nonce = os.urandom(12)
    ciphertext = AESGCM(legacy_key).encrypt(nonce, b"legacy phase data", None)

    from engine.omega_phase_encryptor import EncryptedPayload

    encryptor = OmegaPhaseEncryptor(project=project)
    payload = EncryptedPayload(
        ciphertext=ciphertext, nonce=nonce, checksum="", key_id="phase.key", created_at=""
    )
    assert encryptor.decrypt_string(payload) == "legacy phase data"


def test_handoff_round_trip_with_env_key(monkeypatch):
    """Phase handoff write/read round trip works with the env-configured key."""
    monkeypatch.setenv("OMEGA_ENCRYPTION_KEY", TEST_KEY_B64)
    handoff = ZeroKnowledgeHandoff(project=_project())
    handoff.write_phase("3_planner", {"goal": "handoff test"})
    assert handoff.read_phase("3_planner")["goal"] == "handoff test"


def test_handoff_no_key_fails_closed(monkeypatch):
    """With no key configured, a handoff write raises instead of writing plaintext."""
    monkeypatch.delenv("OMEGA_ENCRYPTION_KEY", raising=False)
    if (PROJECT_ROOT / ".omega" / "handoff.key").exists():
        pytest.skip("a legacy handoff.key exists in this tree; fail-closed case not isolated")
    handoff = ZeroKnowledgeHandoff(project=_project())
    with pytest.raises(RuntimeError):
        handoff.write_phase("3_planner", {"goal": "must not be written"})
