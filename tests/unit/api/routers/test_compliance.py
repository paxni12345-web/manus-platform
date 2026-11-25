"""Unit tests for compliance router: temporary auditor link expiration."""

from __future__ import annotations

from datetime import timedelta

from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.deps import AuthenticatedUser, get_current_user
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.compliance import ComplianceState, router
from packages.contracts.common import utc_now


def test_auditor_link_expires_and_is_rejected() -> None:
    """Valid auditor link works; expired auditor link returns 401."""
    app = FastAPI()
    register_exception_handlers(app)
    state = ComplianceState()
    app.state.compliance_state = state
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        id="u-1", email="admin@ex.com", name="Admin", role="admin"
    )
    client = TestClient(app)

    res = client.post("/v1/orgs/org-1/compliance/auditor-links", json={"ttl_hours": 1})
    assert res.status_code == 200
    token = res.json()["token"]

    ok = client.get(f"/v1/compliance/auditor/{token}")
    assert ok.status_code == 200
    assert ok.json()["org_id"] == "org-1"

    state.auditor_links[token].expires_at = utc_now() - timedelta(seconds=1)
    expired = client.get(f"/v1/compliance/auditor/{token}")
    assert expired.status_code == 401
