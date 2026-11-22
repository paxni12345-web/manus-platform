"""Unit tests for apps/api/routers/invitations.py."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.deps import AuthenticatedUser, get_current_user
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.invitations import router


def test_invitations_router_create_list_and_revoke() -> None:
    """Creates hashed invitation token, lists pending invites, and revokes."""
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        id="u1", email="u1@test", name="U1"
    )
    client = TestClient(app)

    r = client.post(
        "/v1/orgs/org-1/invitations",
        json={"email": "bob@example.com", "role": "member"},
    )
    assert r.status_code == 200
    iid = r.json()["id"]
    assert "token" in r.json() and r.json()["token_hash"] != r.json()["token"]
    assert len(client.get("/v1/orgs/org-1/invitations").json()["invitations"]) == 1
    assert client.delete(f"/v1/orgs/org-1/invitations/{iid}").json()["revoked"] is True
