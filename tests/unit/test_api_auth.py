"""Unit and endpoint tests for api/server.py authentication and RBAC.

These tests FAIL against the pre-fix verify_api_key, which returned
True for every request (no key, wrong key, PyJWT missing).
"""

import asyncio
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest

PROJECT_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

pytest.importorskip("fastapi")

import api.server as server
from fastapi import HTTPException


@pytest.fixture(autouse=True)
def configured_keys(monkeypatch, tmp_path):
    """Configure one API key per role and a temp audit log for every test."""
    monkeypatch.setenv("AGENTIC_OS_ADMIN_API_KEYS", "admin-secret")
    monkeypatch.setenv("AGENTIC_OS_API_KEYS", "dev-secret")
    monkeypatch.setenv("AGENTIC_OS_AUDITOR_API_KEYS", "audit-secret")
    monkeypatch.setenv("OMEGA_AUDIT_LOG", str(tmp_path / "audit.jsonl"))
    monkeypatch.delenv("JWT_SECRET", raising=False)


def _verify(key):
    """Call verify_api_key directly and return its result or HTTP status code."""
    try:
        return asyncio.run(server.verify_api_key(key))
    except HTTPException as error:
        return error.status_code


def test_missing_key_rejected():
    """No X-API-Key header is rejected with 401."""
    assert _verify(None) == 401
    assert _verify("") == 401


def test_wrong_key_rejected():
    """An unconfigured key is rejected with 401."""
    assert _verify("not-a-configured-key") == 401


def test_correct_keys_accepted_with_roles():
    """Each configured key is accepted and carries its configured role."""
    from security.omega_access import Role

    assert _verify("admin-secret")["role"] == Role.ADMIN
    assert _verify("dev-secret")["role"] == Role.DEVELOPER
    assert _verify("audit-secret")["role"] == Role.AUDITOR


def test_no_keys_configured_rejects_everything(monkeypatch):
    """With no keys configured, even a plausible key is rejected (fail closed)."""
    monkeypatch.delenv("AGENTIC_OS_ADMIN_API_KEYS")
    monkeypatch.delenv("AGENTIC_OS_API_KEYS")
    monkeypatch.delenv("AGENTIC_OS_AUDITOR_API_KEYS")
    assert _verify("dev-secret") == 401


def test_jwt_accepted_with_configured_secret(monkeypatch):
    """A JWT signed with JWT_SECRET is accepted; its role claim is honoured."""
    jwt = pytest.importorskip("jwt")
    monkeypatch.setenv("JWT_SECRET", "test-jwt-secret")
    token = jwt.encode({"sub": "tester", "role": "AUDITOR"}, "test-jwt-secret", algorithm="HS256")
    principal = _verify(token)
    assert principal["subject"] == "tester"
    assert principal["role"].value == "AUDITOR"


def test_jwt_with_wrong_secret_rejected(monkeypatch):
    """A JWT signed with a different secret is rejected with 401."""
    jwt = pytest.importorskip("jwt")
    monkeypatch.setenv("JWT_SECRET", "test-jwt-secret")
    token = jwt.encode({"sub": "tester"}, "some-other-secret", algorithm="HS256")
    assert _verify(token) == 401


def test_jwt_rejected_when_pyjwt_unavailable(monkeypatch):
    """When PyJWT is unavailable a JWT is rejected, never silently accepted."""
    jwt = pytest.importorskip("jwt")
    monkeypatch.setenv("JWT_SECRET", "test-jwt-secret")
    monkeypatch.setattr(server, "JWT_AVAILABLE", False)
    token = jwt.encode({"sub": "tester"}, "test-jwt-secret", algorithm="HS256")
    assert _verify(token) == 401
    # Plain API keys keep working without PyJWT.
    assert _verify("dev-secret")["role"].value == "DEVELOPER"


class _MockBridge:
    """Stand-in for PlanToOmegaBridge returning a fixed successful result."""

    def __init__(self, execution_id):
        """Store the execution id the API layer passes in."""
        self.execution_id = execution_id

    def execute(self, plan_json, max_iterations=3, interactive=False):
        """Return a mock successful execution result."""
        result = Mock()
        result.status = server.ExecutionStatus.SUCCESS
        result.iteration = 1
        result.output_files = []
        result.errors = []
        result.to_dict.return_value = {"status": "success", "iteration": 1}
        return result

    def close(self):
        """Do nothing; the mock holds no resources."""


@pytest.fixture()
def client(monkeypatch):
    """Build a FastAPI TestClient with the bridge mocked out."""
    from fastapi.testclient import TestClient

    monkeypatch.setattr(server, "PlanToOmegaBridge", _MockBridge)
    return TestClient(server.app)


def test_endpoint_rejects_missing_and_wrong_key(client):
    """POST /api/v1/execute refuses requests with no key and with a wrong key."""
    payload = {"goal": "auth test", "request_type": "test", "max_iterations": 1}
    assert client.post("/api/v1/execute", json=payload).status_code == 401
    headers = {"X-API-Key": "wrong-key"}
    assert client.post("/api/v1/execute", json=payload, headers=headers).status_code == 401


def test_endpoint_serves_good_key_and_writes_audit(client, tmp_path):
    """POST /api/v1/execute with a developer key succeeds and is audit-logged."""
    payload = {"goal": "auth test", "request_type": "test", "max_iterations": 1}
    headers = {"X-API-Key": "dev-secret"}
    response = client.post("/api/v1/execute", json=payload, headers=headers)
    assert response.status_code == 200
    audit_path = tmp_path / "audit.jsonl"
    assert audit_path.exists()
    assert '"execute"' in audit_path.read_text()


def test_endpoint_forbids_auditor_execute_but_allows_read(client):
    """An AUDITOR key gets 403 on execute but may read the executions list."""
    payload = {"goal": "auth test", "request_type": "test", "max_iterations": 1}
    headers = {"X-API-Key": "audit-secret"}
    assert client.post("/api/v1/execute", json=payload, headers=headers).status_code == 403
    assert client.get("/api/v1/executions", headers=headers).status_code == 200
    assert client.get("/api/v1/executions").status_code == 401
