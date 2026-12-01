"""Unit tests for security/omega_access.py RBAC."""

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from security.omega_access import (
    Role,
    configured_api_keys,
    enforce,
    has_permission,
    role_for_api_key,
)


def test_role_for_configured_keys(monkeypatch):
    """Keys listed in the per-role env vars resolve to their roles."""
    monkeypatch.setenv("AGENTIC_OS_ADMIN_API_KEYS", "admin-key-1, admin-key-2")
    monkeypatch.setenv("AGENTIC_OS_API_KEYS", "dev-key-1")
    monkeypatch.setenv("AGENTIC_OS_AUDITOR_API_KEYS", "audit-key-1")
    assert role_for_api_key("admin-key-1") == Role.ADMIN
    assert role_for_api_key("admin-key-2") == Role.ADMIN
    assert role_for_api_key("dev-key-1") == Role.DEVELOPER
    assert role_for_api_key("audit-key-1") == Role.AUDITOR


def test_role_for_unknown_key_is_none(monkeypatch):
    """An unconfigured key, an empty key and None all resolve to no role."""
    monkeypatch.setenv("AGENTIC_OS_API_KEYS", "dev-key-1")
    assert role_for_api_key("wrong-key") is None
    assert role_for_api_key("") is None
    assert role_for_api_key(None) is None


def test_configured_api_keys_empty_by_default(monkeypatch):
    """With no env vars set, no keys are configured."""
    monkeypatch.delenv("AGENTIC_OS_ADMIN_API_KEYS", raising=False)
    monkeypatch.delenv("AGENTIC_OS_API_KEYS", raising=False)
    monkeypatch.delenv("AGENTIC_OS_AUDITOR_API_KEYS", raising=False)
    assert configured_api_keys() == {}


def test_permission_matrix():
    """The role/permission matrix matches the documented RBAC claims."""
    assert has_permission(Role.ADMIN, "execute")
    assert has_permission(Role.ADMIN, "validate")
    assert has_permission(Role.ADMIN, "read")
    assert has_permission(Role.ADMIN, "admin")
    assert has_permission(Role.DEVELOPER, "execute")
    assert has_permission(Role.DEVELOPER, "validate")
    assert has_permission(Role.DEVELOPER, "read")
    assert not has_permission(Role.DEVELOPER, "admin")
    assert not has_permission(Role.AUDITOR, "execute")
    assert not has_permission(Role.AUDITOR, "validate")
    assert has_permission(Role.AUDITOR, "read")
    assert not has_permission(Role.AUDITOR, "admin")


def test_permission_denied_for_unknown_permission_and_no_role():
    """Unknown permissions and a missing role are always denied."""
    assert not has_permission(Role.ADMIN, "no-such-permission")
    assert not has_permission(None, "read")


def test_enforce_allows_and_denies():
    """enforce() returns None for allowed pairs and raises PermissionError otherwise."""
    assert enforce(Role.DEVELOPER, "execute") is None
    with pytest.raises(PermissionError):
        enforce(Role.AUDITOR, "execute")
    with pytest.raises(PermissionError):
        enforce(None, "read")
