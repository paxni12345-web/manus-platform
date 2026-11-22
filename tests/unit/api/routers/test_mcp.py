"""Unit tests for apps/api/routers/mcp.py."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.deps import AuthenticatedUser, get_current_user
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.mcp import router


def test_mcp_router_crud_and_https_validation() -> None:
    """Rejects non-https remote URLs and supports CRUD for valid MCP servers."""
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        id="u1", email="u1@test", name="U1"
    )
    client = TestClient(app)

    bad = client.post(
        "/v1/mcp",
        json={"name": "s1", "transport": "https", "url": "http://insecure.test"},
    )
    assert bad.status_code == 422

    ok = client.post(
        "/v1/mcp",
        json={"name": "s1", "transport": "https", "url": "https://mcp.test"},
    )
    assert ok.status_code == 200
    sid = ok.json()["id"]
    assert len(client.get("/v1/mcp").json()["servers"]) == 1
    assert client.delete(f"/v1/mcp/{sid}").json()["deleted"] is True
