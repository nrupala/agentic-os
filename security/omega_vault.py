"""
OMEGA Vault
===========
Encrypted named-secret store for agentic-OS (README phase 14).

The vault keeps a single JSON map of name -> secret value, encrypted
as one AES-256-GCM payload through engine/omega_phase_encryptor.py
(OmegaPhaseEncryptor). The key comes from that module's arrangement:
the OMEGA_ENCRYPTION_KEY environment variable (base64-encoded
32-byte key) or a pre-existing legacy phase.key file. With no key
configured, every vault operation raises instead of storing or
returning plaintext.

Storage: .omega/encryptions/<project>/vault.json.enc holding a JSON
object {"nonce": base64, "ciphertext": base64}.
"""

import base64
import json
import sys
from pathlib import Path
from typing import Dict, List, Optional

PROJECT_ROOT = Path(__file__).parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

try:
    from engine.omega_phase_encryptor import EncryptedPayload, OmegaPhaseEncryptor
except ImportError:  # engine/ itself on sys.path
    from omega_phase_encryptor import EncryptedPayload, OmegaPhaseEncryptor


class OmegaVault:
    """Encrypted name -> secret store backed by OmegaPhaseEncryptor."""

    def __init__(self, project: str = "vault"):
        """Initialise a vault for a project, creating its encryptor and file path."""
        self.project = project
        self._encryptor = OmegaPhaseEncryptor(project=project)
        self._vault_file = self._encryptor.omega_dir / "vault.json.enc"

    def _load_map(self) -> Dict[str, str]:
        """Decrypt and return the stored name -> secret map (empty when no vault file)."""
        if not self._vault_file.exists():
            return {}
        raw = json.loads(self._vault_file.read_text(encoding="utf-8"))
        payload = EncryptedPayload(
            ciphertext=base64.b64decode(raw["ciphertext"]),
            nonce=base64.b64decode(raw["nonce"]),
            checksum=raw.get("checksum", ""),
            key_id=raw.get("key_id", "phase.key"),
            created_at=raw.get("created_at", ""),
        )
        return json.loads(self._encryptor.decrypt_string(payload))

    def _store_map(self, mapping: Dict[str, str]) -> None:
        """Encrypt and write the full name -> secret map."""
        payload = self._encryptor.encrypt_string(json.dumps(mapping))
        raw = {
            "nonce": base64.b64encode(payload.nonce).decode("ascii"),
            "ciphertext": base64.b64encode(payload.ciphertext).decode("ascii"),
            "checksum": payload.checksum,
            "key_id": payload.key_id,
            "created_at": payload.created_at,
        }
        self._vault_file.write_text(json.dumps(raw, indent=2), encoding="utf-8")

    def store(self, name: str, value: str) -> None:
        """Store one secret under a name, replacing any existing value."""
        mapping = self._load_map()
        mapping[name] = value
        self._store_map(mapping)

    def get(self, name: str) -> Optional[str]:
        """Return the secret stored under a name, or None when absent."""
        return self._load_map().get(name)

    def delete(self, name: str) -> bool:
        """Delete the secret stored under a name; return True when one was removed."""
        mapping = self._load_map()
        if name not in mapping:
            return False
        del mapping[name]
        self._store_map(mapping)
        return True

    def names(self) -> List[str]:
        """Return the sorted list of stored secret names (never the values)."""
        return sorted(self._load_map().keys())


__all__ = ["OmegaVault"]
