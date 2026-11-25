"""Unit tests for admin_users router: admin-only access and audit logging."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from apps.api.deps import AuthenticatedUser, get_current_user, get_uow
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.admin_users import router


@dataclass
class FakeUser:
    id: str
    email: str
    name: str
    role: str = "user"
    plan_id: str = "free"
    is_active: bool = True
    created_at: datetime = datetime(2026, 11, 25, 10, 0, tzinfo=UTC)


@dataclass
class FakePage:
    items: list[FakeUser]
    next_cursor: str | None = None
    has_more: bool = False


class StubUsersUoW:
    def __init__(self) -> None:
        self.user = FakeUser(id="usr_1", email="u1@example.com", name="User 1")
        self.audit_records: list[tuple[str, str, str]] = []
        self.users = self
        self.audit = self

    async def paginate(self, **_kw: Any) -> FakePage:
        return FakePage(items=[self.user])

    async def get(self, user_id: str) -> FakeUser | None:
        return self.user if user_id == self.user.id else None

    async def record(
        self,
        actor: str,
        action: str,
        target: str,
        meta: dict[str, Any],
        ip: str | None,
    ) -> None:
        _ = (meta, ip)
        self.audit_records.append((actor, action, target))


@pytest.mark.asyncio
async def test_admin_users_requires_admin_and_audits_mutations() -> None:
    uow = StubUsersUoW()
    regular = AuthenticatedUser(
        id="usr_1", email="u1@example.com", name="User 1", role="user"
    )
    admin = AuthenticatedUser(
        id="adm_1", email="adm@example.com", name="Admin", role="admin"
    )
    current = [regular]

    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: current[0]
    app.dependency_overrides[get_uow] = lambda: uow

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://localhost:8000"
    ) as client:
        for method, path, payload in (
            ("GET", "/v1/admin/users", None),
            ("PATCH", "/v1/admin/users/usr_1", {"plan_id": "pro"}),
            (
                "POST",
                "/v1/admin/users/usr_1/impersonate-readonly",
                {"reason": "support check"},
            ),
        ):
            res = await client.request(method, path, json=payload)
            assert res.status_code == 403
            assert res.json()["code"] == "AUTH_FORBIDDEN"

        current[0] = admin
        list_resp = await client.get("/v1/admin/users")
        assert list_resp.status_code == 200
        assert list_resp.json()["items"][0]["id"] == "usr_1"

        patch_resp = await client.patch(
            "/v1/admin/users/usr_1", json={"plan_id": "pro", "is_active": False}
        )
        assert patch_resp.status_code == 200
        assert patch_resp.json()["plan_id"] == "pro"
        assert patch_resp.json()["is_active"] is False

        imp_resp = await client.post(
            "/v1/admin/users/usr_1/impersonate-readonly",
            json={"reason": "debug billing"},
        )
        assert imp_resp.status_code == 200
        assert imp_resp.json()["read_only"] is True
        assert uow.audit_records == [
            ("adm_1", "admin.update_user", "usr_1"),
            ("adm_1", "admin.impersonate_readonly", "usr_1"),
        ]
