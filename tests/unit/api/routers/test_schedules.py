"""Unit tests for apps/api/routers/schedules.py."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.deps import AuthenticatedUser, get_current_user
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.schedules import router


def test_schedules_router_crud() -> None:
    """Creates, lists, and deletes user schedules."""
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        id="u1", email="u1@test", name="U1"
    )
    client = TestClient(app)

    r = client.post(
        "/v1/schedules",
        json={"name": "Morning AI", "cron_expr": "0 8 * * *", "prompt": "News"},
    )
    assert r.status_code == 200
    sid = r.json()["id"]
    assert len(client.get("/v1/schedules").json()["schedules"]) == 1
    assert client.delete(f"/v1/schedules/{sid}").json()["deleted"] is True
