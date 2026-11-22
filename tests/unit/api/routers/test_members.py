"""Unit tests for apps/api/routers/members.py."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.deps import AuthenticatedUser, get_current_user
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.members import router


def test_members_router_list_update_and_remove() -> None:
    """Lists members, updates role, and removes member."""
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)
    app.state.org_members_store = {
        "org-1": {"m1": {"id": "m1", "user_id": "u2", "role": "member"}}
    }
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        id="u1", email="u1@test", name="U1"
    )
    client = TestClient(app)

    assert len(client.get("/v1/orgs/org-1/members").json()["members"]) == 1
    upd = client.patch("/v1/orgs/org-1/members/m1", json={"role": "admin"})
    assert upd.status_code == 200 and upd.json()["role"] == "admin"
    assert client.delete("/v1/orgs/org-1/members/m1").json()["removed"] is True
