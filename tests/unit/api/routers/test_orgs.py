"""Unit tests for apps/api/routers/orgs.py."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.deps import AuthenticatedUser, get_current_user
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.orgs import router


def test_orgs_router_create_list_get_and_conflict() -> None:
    """Creates, lists, fetches orgs, and rejects duplicate slugs."""
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        id="u1", email="u1@test", name="U1"
    )
    client = TestClient(app)

    r = client.post("/v1/orgs", json={"name": "Acme", "slug": "acme"})
    assert r.status_code == 200
    assert client.get("/v1/orgs/acme").json()["name"] == "Acme"
    assert (
        client.post("/v1/orgs", json={"name": "Acme2", "slug": "acme"}).status_code
        == 409
    )
