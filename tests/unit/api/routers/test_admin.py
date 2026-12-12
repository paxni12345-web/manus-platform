"""Unit tests for admin router: non-admin 403 rejection and operational kill switch."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from apps.api.deps import AuthenticatedUser, get_current_user, get_uow
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.admin import router
from apps.api.routers.admin_sandboxes import router as admin_sandboxes_router
from apps.api.routers.admin_tasks import router as admin_tasks_router
from packages.contracts.sandbox import SandboxStatus
from packages.contracts.task import TaskStatus


@dataclass
class FakeTask:
    id: str
    user_id: str
    title: str
    mode: str = "fast"
    status: str = "running"
    spent_usd: Decimal = Decimal("0.20")
    sandbox_id: str | None = "sbx_01"
    created_at: datetime = datetime(2026, 11, 15, 10, 0, tzinfo=UTC)
    finished_at: datetime | None = None


@dataclass
class FakeSandbox:
    id: str
    task_id: str = "tsk_01"
    provider: str = "docker"
    external_id: str = "ctr_123"
    status: str = "busy"
    endpoint: str | None = "http://127.0.0.1:9001"
    created_at: datetime = datetime(2026, 11, 15, 10, 0, tzinfo=UTC)
    expires_at: datetime | None = None


@dataclass
class FakeTaskPage:
    items: list[FakeTask]
    next_cursor: str | None = None
    has_more: bool = False


class StubAdminUoW:
    def __init__(self) -> None:
        self.task = FakeTask(id="tsk_01", user_id="usr_1", title="Running Task")
        self.sandbox = FakeSandbox(id="sbx_01")
        self.audit_records: list[tuple[str, str, str]] = []
        self.tasks = self
        self.sandboxes = self
        self.audit = self

    async def paginate(self, **_kw: Any) -> FakeTaskPage:
        return FakeTaskPage(items=[self.task])

    async def list(self, *_args: Any, **_kw: Any) -> list[FakeSandbox]:
        return [self.sandbox]

    async def get(self, task_id: str) -> FakeTask | None:
        return self.task if task_id == self.task.id else None

    async def transition(
        self, task_id: str, expected_from: TaskStatus, target: TaskStatus
    ) -> FakeTask | None:
        _ = expected_from
        if task_id != self.task.id:
            return None
        self.task.status = target.value
        return self.task

    async def set_status(
        self, sandbox_id: str, status: SandboxStatus
    ) -> FakeSandbox | None:
        if sandbox_id == self.sandbox.id:
            self.sandbox.status = status.value
            return self.sandbox
        return None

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
async def test_regular_user_rejected_with_403_and_admin_can_inspect_and_kill() -> None:
    uow = StubAdminUoW()
    regular_user = AuthenticatedUser(
        id="usr_regular", email="user@example.com", name="User", role="user"
    )
    admin_user = AuthenticatedUser(
        id="usr_admin", email="admin@example.com", name="Admin", role="admin"
    )
    current_actor = [regular_user]

    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)
    app.include_router(admin_tasks_router)
    app.include_router(admin_sandboxes_router)
    app.dependency_overrides[get_current_user] = lambda: current_actor[0]
    app.dependency_overrides[get_uow] = lambda: uow

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://localhost:8000"
    ) as client:
        # Non-admin user receives 403 AUTH_FORBIDDEN on all admin routes.
        for method, path in (
            ("GET", "/v1/admin/tasks"),
            ("GET", "/v1/admin/sandboxes"),
            ("POST", "/v1/admin/tasks/tsk_01/kill"),
        ):
            res = await client.request(method, path)
            assert res.status_code == 403
            assert res.json()["code"] == "AUTH_FORBIDDEN"

        # Switch to admin principal.
        current_actor[0] = admin_user
        tasks_resp = await client.get("/v1/admin/tasks")
        assert tasks_resp.status_code == 200
        assert len(tasks_resp.json()["items"]) == 1

        sbx_resp = await client.get("/v1/admin/sandboxes")
        assert sbx_resp.status_code == 200
        assert sbx_resp.json()[0]["id"] == "sbx_01"

        kill_resp = await client.post("/v1/admin/tasks/tsk_01/kill")
        assert kill_resp.status_code == 200
        kill_body = kill_resp.json()
        assert kill_body == {
            "task_id": "tsk_01",
            "status": "cancelled",
            "killed": True,
        }
        assert uow.sandbox.status == "stopped"
        assert uow.audit_records == [("usr_admin", "admin.kill_task", "tsk_01")]

        ov = await client.get("/v1/admin/overview")
        assert ov.status_code == 200
        assert "running_tasks" in ov.json()

        ann_post = await client.post(
            "/v1/admin/announcements",
            json={"title": "Maintenance", "body": "Soon", "variant": "info"},
        )
        assert ann_post.status_code == 200
        assert len((await client.get("/v1/admin/announcements")).json()["items"]) == 1

        audit_resp = await client.get("/v1/admin/audit")
        assert audit_resp.status_code == 200
        assert "items" in audit_resp.json()
