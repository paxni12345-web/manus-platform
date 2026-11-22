"""Unit tests for apps/api/routers/takeover.py."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.deps import AuthenticatedUser, get_current_user
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.takeover import router


def test_takeover_router_owner_activate_and_release() -> None:
    """Activates requested takeover for owner, mints WS URL, and releases."""
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)
    app.state.takeover_sessions = {
        "t1": {"task_id": "t1", "owner_user_id": "u1", "state": "requested"}
    }
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        id="u1", email="u1@test", name="U1"
    )
    client = TestClient(app)

    act = client.post("/v1/takeover/t1/activate")
    assert act.status_code == 200
    assert act.json()["state"] == "active"
    assert "sig=" in act.json()["ws_url"]

    rel = client.post("/v1/takeover/t1/release")
    assert rel.status_code == 200 and rel.json()["state"] == "released"

    # Non-owner cannot view
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        id="u2", email="u2@test", name="U2"
    )
    assert client.get("/v1/takeover/t1").status_code == 404
