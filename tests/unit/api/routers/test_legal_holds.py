"""Unit tests for legal_holds router: legal-role RBAC and mandatory audit log."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.deps import AuthenticatedUser, get_current_user
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.legal_holds import LegalHoldState, router


def _make_client(role: str = "legal") -> tuple[TestClient, LegalHoldState]:
    app = FastAPI()
    register_exception_handlers(app)
    state = LegalHoldState()
    state.corpus.append({"org_id": "org-1", "user_id": "u-9", "text": "Project Apollo"})
    app.state.legal_hold_state = state
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        id="u-legal", email="legal@ex.com", name="Counsel", role=role
    )
    return TestClient(app), state


def test_legal_holds_requires_legal_role() -> None:
    """Non-legal users receive 403 on legal hold endpoints."""
    client, _ = _make_client(role="user")
    res = client.post(
        "/v1/orgs/org-1/legal-holds",
        json={"reason": "Litigation hold 2026", "user_ids": ["u-9"]},
    )
    assert res.status_code == 403


def test_legal_holds_lifecycle_and_audit_trail() -> None:
    """Every legal hold and eDiscovery call records an immutable audit entry."""
    client, state = _make_client(role="legal")
    c_res = client.post(
        "/v1/orgs/org-1/legal-holds",
        json={"reason": "Regulatory inquiry", "user_ids": ["u-9"]},
    )
    assert c_res.status_code == 200
    hold_id = c_res.json()["hold_id"]

    s_res = client.post(
        "/v1/orgs/org-1/ediscovery/search",
        json={"query": "Apollo", "user_ids": ["u-9"]},
    )
    assert s_res.status_code == 200
    assert s_res.json()["count"] == 1

    e_res = client.post(f"/v1/orgs/org-1/legal-holds/{hold_id}/export")
    assert e_res.status_code == 200

    r_res = client.post(f"/v1/orgs/org-1/legal-holds/{hold_id}/release")
    assert r_res.status_code == 200
    assert r_res.json()["active"] is False

    actions = [entry["action"] for entry in state.audit_log]
    assert actions == [
        "legal_hold.create",
        "ediscovery.search",
        "legal_hold.export",
        "legal_hold.release",
    ]
