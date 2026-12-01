"""
OMEGA RBAC Access Control
=========================
Role-based access control for agentic-OS (README phase 15).

Roles and permissions are defined here, in one place:

- ADMIN: every permission.
- DEVELOPER: execute, validate, read.
- AUDITOR: read only.

API keys are configured through environment variables, one
comma-separated list per role:

- AGENTIC_OS_ADMIN_API_KEYS
- AGENTIC_OS_API_KEYS (DEVELOPER keys)
- AGENTIC_OS_AUDITOR_API_KEYS

No key is hard-coded. A key that is not present in one of these
lists has no role and is rejected by the API layer.
"""

import hmac
import os
from enum import Enum
from typing import Dict, Optional


class Role(str, Enum):
    """Access roles recognised by the OMEGA security layer."""

    ADMIN = "ADMIN"
    DEVELOPER = "DEVELOPER"
    AUDITOR = "AUDITOR"


# Permission map: permission name -> roles allowed to use it.
PERMISSIONS: Dict[str, frozenset] = {
    "execute": frozenset({Role.ADMIN, Role.DEVELOPER}),
    "validate": frozenset({Role.ADMIN, Role.DEVELOPER}),
    "read": frozenset({Role.ADMIN, Role.DEVELOPER, Role.AUDITOR}),
    "admin": frozenset({Role.ADMIN}),
}

# Environment variable holding the comma-separated key list per role.
ROLE_KEY_ENV_VARS: Dict[Role, str] = {
    Role.ADMIN: "AGENTIC_OS_ADMIN_API_KEYS",
    Role.DEVELOPER: "AGENTIC_OS_API_KEYS",
    Role.AUDITOR: "AGENTIC_OS_AUDITOR_API_KEYS",
}


def configured_api_keys() -> Dict[str, Role]:
    """Return the configured API key -> role map, read from the environment.

    Reads each role's comma-separated key list from its environment
    variable on every call, so configuration changes and test
    overrides take effect without a restart.
    """
    keys: Dict[str, Role] = {}
    for role, env_var in ROLE_KEY_ENV_VARS.items():
        raw = os.getenv(env_var, "")
        for item in raw.split(","):
            key = item.strip()
            if key:
                keys[key] = role
    return keys


def role_for_api_key(api_key: Optional[str]) -> Optional[Role]:
    """Return the role for an API key, or None when the key is not configured.

    Compares against every configured key with a constant-time
    comparison so the check does not leak key prefixes through timing.
    """
    if not api_key:
        return None
    matched: Optional[Role] = None
    for configured_key, role in configured_api_keys().items():
        if hmac.compare_digest(api_key, configured_key):
            matched = role
    return matched


def has_permission(role: Optional[Role], permission: str) -> bool:
    """Return True when the role is allowed the named permission.

    Unknown permissions and a missing role are always denied.
    """
    if role is None:
        return False
    allowed = PERMISSIONS.get(permission)
    if allowed is None:
        return False
    return role in allowed


def enforce(role: Optional[Role], permission: str) -> None:
    """Raise PermissionError when the role lacks the named permission.

    Returns None when the role is allowed.
    """
    if not has_permission(role, permission):
        raise PermissionError(
            f"Role {role.value if role else 'NONE'} lacks permission '{permission}'"
        )


__all__ = [
    "Role",
    "PERMISSIONS",
    "ROLE_KEY_ENV_VARS",
    "configured_api_keys",
    "role_for_api_key",
    "has_permission",
    "enforce",
]
