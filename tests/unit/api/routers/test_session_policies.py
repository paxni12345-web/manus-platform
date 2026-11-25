"""Unit tests for session_policies router: self-lockout warning and recovery."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.deps import AuthenticatedUser, get_current_user
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.session_policies import SessionPolicyState, router


def test_ip_allowlist_self_lockout_warning_and_recovery() -> None:
    """Excluding caller IP emits warning and recovery token that clears allowlist."""
    app = FastAPI()
    register_exception_handlers(app)
    app.state.session_policy_state = SessionPolicyState()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        id="u-1", email="admin@ex.com", name="Admin", role="admin"
    )
    client = TestClient(app)

    res = client.put(
        "/v1/orgs/org-1/ip-allowlist",
        json={"cidrs": ["10.20.30.0/24"], "recovery_bypass_enabled": True},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["self_lockout_warning"] is not None
    token = data["recovery_token"]
    assert isinstance(token, str) and len(token) >= 8

    bad_rec = client.post(
        "/v1/orgs/org-1/ip-allowlist/recover", json={"recovery_token": "wrong-token"}
    )
    assert bad_rec.status_code == 403

    ok_rec = client.post(
        "/v1/orgs/org-1/ip-allowlist/recover", json={"recovery_token": token}
    )
    assert ok_rec.status_code == 200
    assert ok_rec.json()["recovered"] is True
    assert ok_rec.json()["cidrs"] == []
