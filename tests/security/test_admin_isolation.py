"""Security tests verifying non-admins and standard admins are isolated."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

from apps.api.deps import AuthenticatedUser, get_current_user, get_uow
from apps.api.routers.admin_flags import router as admin_flags_router
from apps.api.routers.admin_system import router as admin_system_router
from apps.api.routers.admin_users import router as admin_users_router
from packages.config.settings import get_settings
from packages.contracts.errors import AppError


@dataclass
class _StubUow:
    users: dict[str, Any] = field(default_factory=dict)


def _build_admin_app(principal: AuthenticatedUser | None) -> TestClient:
    app = FastAPI()

    @app.exception_handler(AppError)
    async def _on_app_error(_req: object, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.http_status, content={"code": exc.code.value}
        )

    if principal is not None:
        app.dependency_overrides[get_current_user] = lambda: principal
    app.dependency_overrides[get_uow] = lambda: _StubUow()
    app.include_router(admin_users_router)
    app.include_router(admin_flags_router)
    app.include_router(admin_system_router)
    return TestClient(app)


@pytest.mark.security
@pytest.mark.parametrize(
    ("method", "path", "payload"),
    [
        ("GET", "/v1/admin/users", None),
        ("GET", "/v1/admin/flags", None),
        ("PUT", "/v1/admin/flags/new_ui", {"enabled": True, "rules": {}}),
        ("POST", "/v1/admin/kill-switch", {"disable_new_tasks": True}),
        ("POST", "/v1/admin/maintenance", {"enabled": True}),
        ("GET", "/v1/admin/dlq", None),
    ],
)
@pytest.mark.parametrize("role", ["user", "member", "org_admin", "viewer"])
def test_non_admin_roles_blocked_from_all_admin_endpoints(
    method: str, path: str, payload: dict[str, Any] | None, role: str
) -> None:
    """Non-admin roles receive 403 AUTH_FORBIDDEN on every admin endpoint."""
    user = AuthenticatedUser(id="usr_1", email="u@manus.test", name="User", role=role)
    client = _build_admin_app(user)
    resp = client.request(method, path, json=payload)
    assert resp.status_code == 403


@pytest.mark.security
def test_standard_admin_blocked_from_super_admin_controls() -> None:
    """Standard admin without super-admin elevation cannot toggle kill-switch."""
    admin = AuthenticatedUser(
        id="adm_std", email="adm@manus.test", name="Admin", role="admin"
    )
    client = _build_admin_app(admin)

    assert (
        client.post(
            "/v1/admin/kill-switch", json={"disable_new_tasks": True}
        ).status_code
        == 403
    )
    assert (
        client.post("/v1/admin/maintenance", json={"enabled": True}).status_code == 403
    )


@pytest.mark.security
def test_unauthenticated_request_rejected_on_admin_routes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Requests with no credentials are rejected with 401."""
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql+asyncpg://test:test@localhost:5432/test"
    )
    get_settings.cache_clear()
    client = _build_admin_app(None)
    assert client.get("/v1/admin/flags").status_code == 401
