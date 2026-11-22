"""Unit tests for apps/api/routers/policies.py."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.deps import AuthenticatedUser, get_current_user
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.policies import router


def test_policies_router_optimistic_locking() -> None:
    """Updates policy with matching version and returns 409 on stale version."""
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        id="u1", email="u1@test", name="U1"
    )
    client = TestClient(app)

    assert client.get("/v1/orgs/org-1/policies").json()["version"] == 0
    upd = client.put(
        "/v1/orgs/org-1/policies",
        json={"version": 0, "denied_tools": ["deploy_site"]},
    )
    assert upd.status_code == 200 and upd.json()["version"] == 1

    stale = client.put(
        "/v1/orgs/org-1/policies",
        json={"version": 0, "denied_tools": []},
    )
    assert stale.status_code == 409
