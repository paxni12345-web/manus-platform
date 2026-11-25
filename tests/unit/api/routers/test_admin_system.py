"""Unit tests for admin_system router: super-admin enforcement on system endpoints."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from apps.api.deps import AuthenticatedUser, get_current_user, get_uow
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.admin_system import router
from packages.platform.kill_switch import KillSwitch
from packages.platform.maintenance_mode import MaintenanceMode


@dataclass
class FakeDlqEntry:
    dlq_id: str
    original_message_id: str = "100-0"
    reason: str = "max_retries_exceeded"
    error_code: str | None = "SANDBOX_TIMEOUT"
    attempts: int = 3
    failed_at: datetime = datetime(2026, 11, 25, 10, 0, tzinfo=UTC)


class FakeDlq:
    def __init__(self) -> None:
        self.entries = [FakeDlqEntry(dlq_id="200-0")]
        self.replayed: list[str] = []

    async def list_entries(self, *, count: int = 50) -> list[FakeDlqEntry]:
        _ = count
        return list(self.entries)

    async def replay(self, dlq_id: str, *, reset_attempt: bool = False) -> str:
        _ = reset_attempt
        self.replayed.append(dlq_id)
        return "300-0"


class StubSystemUoW:
    def __init__(self) -> None:
        self.audits: list[tuple[str, str, str]] = []
        self.audit = self

    async def record(
        self,
        actor: str,
        action: str,
        target: str,
        meta: dict[str, Any],
        ip: str | None,
    ) -> None:
        _ = (meta, ip)
        self.audits.append((actor, action, target))


@pytest.mark.asyncio
async def test_admin_system_requires_super_admin_and_audits_actions() -> None:
    uow = StubSystemUoW()
    regular_user = AuthenticatedUser(
        id="usr_1", email="u@example.com", name="User", role="user"
    )
    normal_admin = AuthenticatedUser(
        id="adm_regular", email="a@example.com", name="Admin", role="admin"
    )
    super_admin = AuthenticatedUser(
        id="adm_super", email="sa@example.com", name="SuperAdmin", role="admin"
    )
    current = [regular_user]

    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)
    app.state.super_admin_ids = {"adm_super"}
    app.state.kill_switch = KillSwitch()
    app.state.maintenance_mode = MaintenanceMode()
    app.state.dlq = FakeDlq()
    app.dependency_overrides[get_current_user] = lambda: current[0]
    app.dependency_overrides[get_uow] = lambda: uow

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://localhost:8000"
    ) as client:
        for actor in (regular_user, normal_admin):
            current[0] = actor
            for method, path, payload in (
                (
                    "POST",
                    "/v1/admin/kill-switch",
                    {"disable_new_tasks": True},
                ),
                ("POST", "/v1/admin/maintenance", {"enabled": True}),
                ("GET", "/v1/admin/dlq", None),
                ("POST", "/v1/admin/dlq/200-0/replay", None),
            ):
                res = await client.request(method, path, json=payload)
                assert res.status_code == 403
                assert res.json()["code"] == "AUTH_FORBIDDEN"

        current[0] = super_admin
        ks_resp = await client.post(
            "/v1/admin/kill-switch",
            json={"disable_new_tasks": True, "reason": "incident"},
        )
        assert ks_resp.status_code == 200
        assert ks_resp.json()["disable_new_tasks"] is True

        mm_resp = await client.post(
            "/v1/admin/maintenance",
            json={"enabled": True, "message": "Scheduled DB upgrade"},
        )
        assert mm_resp.status_code == 200
        assert mm_resp.json()["enabled"] is True

        dlq_list = await client.get("/v1/admin/dlq")
        assert dlq_list.status_code == 200
        assert dlq_list.json()[0]["dlq_id"] == "200-0"

        dlq_replay = await client.post(
            "/v1/admin/dlq/200-0/replay", json={"reset_attempt": True}
        )
        assert dlq_replay.status_code == 200
        assert dlq_replay.json()["new_stream_id"] == "300-0"

        assert [a[1] for a in uow.audits] == [
            "admin.kill_switch",
            "admin.maintenance_mode",
            "admin.dlq_replay",
        ]
