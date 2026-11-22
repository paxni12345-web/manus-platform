"""Unit tests for apps/api/routers/connectors.py."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.deps import AuthenticatedUser, get_current_user
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.connectors import router


def test_connectors_router_connect_list_and_revoke() -> None:
    """Connects, lists, and revokes a user-scoped connector account."""
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        id="u1", email="u1@test", name="U1"
    )
    client = TestClient(app)

    r_conn = client.post(
        "/v1/connectors/connect", json={"connector_id": "gmail", "scopes": ["read"]}
    )
    assert r_conn.status_code == 200
    acc_id = r_conn.json()["account_id"]

    assert len(client.get("/v1/connectors").json()["accounts"]) == 1
    assert client.delete(f"/v1/connectors/{acc_id}").json()["revoked"] is True
    assert client.get("/v1/connectors").json()["accounts"] == []
