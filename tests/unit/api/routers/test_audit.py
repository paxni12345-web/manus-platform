"""Unit tests for org audit router: requires audit.read permission."""

from __future__ import annotations

import base64
import json
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from apps.api.deps import AuthenticatedUser, get_current_user, get_uow
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.audit import router
from packages.contracts.common import UserId
from packages.contracts.org import Member, Role

ORG_ID = "01ARZ3NDEKTSV4RRFFQ69G5FAV"


@dataclass
class FakeAuditRow:
    id: str
    actor: str
    action: str
    target: str
    meta: dict[str, Any] = field(default_factory=dict)
    ip: str | None = None
    created_at: datetime = datetime(2026, 11, 25, 10, 0, tzinfo=UTC)


@dataclass
class FakeAuditPage:
    items: list[FakeAuditRow]
    next_cursor: str | None = None
    has_more: bool = False


class StubAuditUoW:
    def __init__(self) -> None:
        self.rows = [
            FakeAuditRow(
                id="aud_1",
                actor="usr_owner",
                action="org.update",
                target=ORG_ID,
                meta={"field": "name"},
            )
        ]
        self.recorded: list[tuple[str, str, str]] = []
        self.audit = self

    async def query(self, **_kw: Any) -> FakeAuditPage:
        return FakeAuditPage(items=self.rows)

    async def record(
        self,
        actor: str,
        action: str,
        target: str,
        meta: dict[str, Any],
        ip: str | None,
    ) -> None:
        _ = (meta, ip)
        self.recorded.append((actor, action, target))


@pytest.mark.asyncio
async def test_audit_requires_audit_read_and_exports_json_and_csv() -> None:
    uow = StubAuditUoW()
    member_user = AuthenticatedUser(
        id="usr_member", email="m@example.com", name="Member", role="user"
    )
    owner_user = AuthenticatedUser(
        id="usr_owner", email="o@example.com", name="Owner", role="user"
    )
    current = [member_user]

    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)
    app.state.org_members = {
        (ORG_ID, "usr_member"): Member(
            org_id=ORG_ID,
            user_id=UserId("usr_member"),
            role=Role.member,
            status="active",
        ),
        (ORG_ID, "usr_owner"): Member(
            org_id=ORG_ID,
            user_id=UserId("usr_owner"),
            role=Role.owner,
            status="active",
        ),
    }
    app.dependency_overrides[get_current_user] = lambda: current[0]
    app.dependency_overrides[get_uow] = lambda: uow

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://localhost:8000"
    ) as client:
        # Regular member without audit.read gets 403 ORG_PERMISSION_DENIED.
        r1 = await client.get(f"/v1/orgs/{ORG_ID}/audit")
        assert r1.status_code == 403
        assert r1.json()["code"] == "ORG_PERMISSION_DENIED"

        r2 = await client.post(
            f"/v1/orgs/{ORG_ID}/audit/export", json={"format": "json"}
        )
        assert r2.status_code == 403
        assert r2.json()["code"] == "ORG_PERMISSION_DENIED"

        # Owner with audit.read succeeds.
        current[0] = owner_user
        list_resp = await client.get(f"/v1/orgs/{ORG_ID}/audit")
        assert list_resp.status_code == 200
        assert len(list_resp.json()["items"]) == 1

        exp_json = await client.post(
            f"/v1/orgs/{ORG_ID}/audit/export", json={"format": "json"}
        )
        assert exp_json.status_code == 200
        body = exp_json.json()
        assert body["record_count"] == 1
        decoded = json.loads(base64.b64decode(body["payload_base64"]).decode("utf-8"))
        assert decoded[0]["id"] == "aud_1"

        exp_csv = await client.post(
            f"/v1/orgs/{ORG_ID}/audit/export", json={"format": "csv"}
        )
        assert exp_csv.status_code == 200
        csv_text = base64.b64decode(exp_csv.json()["payload_base64"]).decode("utf-8")
        assert "aud_1" in csv_text
        assert len(uow.recorded) == 2
