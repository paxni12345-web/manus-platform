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


def test_memories_web_endpoints_crud_search_settings_export() -> None:
    """Web `/v1/memories` endpoints support CRUD, search, settings, and export."""
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        id="u1", email="u1@test", name="U1"
    )
    client = TestClient(app)

    assert client.get("/v1/memories/settings").json() == {"enabled": True}
    assert client.patch("/v1/memories/settings", json={"enabled": False}).json() == {
        "enabled": False
    }

    created = client.post(
        "/v1/memories", json={"content": "Prefer dark mode", "category": "ui"}
    )
    assert created.status_code == 200
    mid = created.json()["id"]

    listed = client.get("/v1/memories")
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    searched = client.get("/v1/memories/search", params={"q": "dark"})
    assert len(searched.json()) == 1
    assert client.get("/v1/memories/search", params={"q": "missing"}).json() == []

    patched = client.patch(f"/v1/memories/{mid}", json={"content": "Prefer light mode"})
    assert patched.status_code == 200
    assert patched.json()["content"] == "Prefer light mode"

    exported = client.get("/v1/memories/export").json()
    assert "exported_at" in exported
    assert len(exported["items"]) == 1

    assert client.delete(f"/v1/memories/{mid}").json()["deleted"] is True
    assert client.get("/v1/memories").json() == []
