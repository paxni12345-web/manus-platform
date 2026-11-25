"""Unit tests for admin_orgs router: admin-only access and audit logging."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from apps.api.deps import AuthenticatedUser, get_current_user, get_uow
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.admin_orgs import router


@dataclass
class FakeOrg:
    id: str
    name: str
    slug: str
    plan_id: str = "free"
    sso_enforced: bool = False
    created_at: datetime = datetime(2026, 11, 25, 10, 0, tzinfo=UTC)


@dataclass
class FakePage:
    items: list[FakeOrg]
    next_cursor: str | None = None
    has_more: bool = False


class StubOrgsUoW:
    def __init__(self) -> None:
        self.org = FakeOrg(id="org_1", name="Acme", slug="acme")
        self.audit_records: list[tuple[str, str, str]] = []
        self.orgs = self
        self.audit = self

    async def paginate(self, **_kw: Any) -> FakePage:
        return FakePage(items=[self.org])

    async def get(self, org_id: str) -> FakeOrg | None:
        return self.org if org_id == self.org.id else None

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
async def test_admin_orgs_requires_admin_and_audits_patch() -> None:
    uow = StubOrgsUoW()
    regular = AuthenticatedUser(
        id="usr_1", email="u1@example.com", name="User", role="user"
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
            ("GET", "/v1/admin/orgs", None),
            ("PATCH", "/v1/admin/orgs/org_1", {"plan_id": "enterprise"}),
        ):
            res = await client.request(method, path, json=payload)
            assert res.status_code == 403
            assert res.json()["code"] == "AUTH_FORBIDDEN"

        current[0] = admin
        list_resp = await client.get("/v1/admin/orgs")
        assert list_resp.status_code == 200
        assert list_resp.json()["items"][0]["slug"] == "acme"

        patch_resp = await client.patch(
            "/v1/admin/orgs/org_1",
            json={"plan_id": "enterprise", "sso_enforced": True},
        )
        assert patch_resp.status_code == 200
        assert patch_resp.json()["plan_id"] == "enterprise"
        assert patch_resp.json()["sso_enforced"] is True
        assert uow.audit_records == [("adm_1", "admin.update_org", "org_1")]
