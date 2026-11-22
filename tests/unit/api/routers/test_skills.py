"""Unit tests for apps/api/routers/skills.py."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.deps import AuthenticatedUser, get_current_user
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.skills import router


def test_skills_router_install_list_and_uninstall() -> None:
    """Installs valid skill, blocks disallowed permission, and uninstalls."""
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        id="u1", email="u1@test", name="U1"
    )
    client = TestClient(app)

    bad = client.post(
        "/v1/skills/install",
        json={"name": "evil", "description": "bad", "permissions": ["network_exfil"]},
    )
    assert bad.status_code == 403

    ok = client.post(
        "/v1/skills/install",
        json={"name": "csv", "description": "Summarize CSV", "permissions": ["read"]},
    )
    assert ok.status_code == 200
    assert len(client.get("/v1/skills").json()["skills"]) == 1
    assert client.delete("/v1/skills/csv").json()["uninstalled"] is True
