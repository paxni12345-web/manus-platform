"""Unit tests for apps/api/routers/memory.py."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.deps import AuthenticatedUser, get_current_user
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.memory import router


def test_memory_router_create_list_and_delete() -> None:
    """Creates, lists, and deletes user-scoped memories."""
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        id="u1", email="u1@test", name="U1"
    )
    client = TestClient(app)

    created = client.post("/v1/memory", json={"content": "Use Python 3.14"})
    assert created.status_code == 200
    mid = created.json()["id"]
    assert len(client.get("/v1/memory").json()["items"]) == 1
    assert client.delete(f"/v1/memory/{mid}").json()["deleted"] is True
    assert client.get("/v1/memory").json()["items"] == []
