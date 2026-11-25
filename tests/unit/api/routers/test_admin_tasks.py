"""Unit tests for admin_tasks router: inspect steps/events and kill + cleanup."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from apps.api.deps import AuthenticatedUser, get_current_user, get_uow
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.admin_tasks import router
from packages.contracts.sandbox import SandboxStatus
from packages.contracts.task import TaskStatus


@dataclass
class FakeTask:
    id: str
    user_id: str = "usr_1"
    title: str = "Long Task"
    mode: str = "fast"
    status: str = "running"
    spent_usd: Decimal = Decimal("0.15")
    sandbox_id: str | None = "sbx_01"
    created_at: datetime = datetime(2026, 11, 25, 10, 0, tzinfo=UTC)
    finished_at: datetime | None = None


@dataclass
class FakeStep:
    id: str
    seq: int
    tool: str
    status: str = "completed"
    duration_ms: int | None = 120
    cost_usd: Decimal = Decimal("0.01")


@dataclass
class FakeEvent:
    id: str
    seq: int
    type: str
    payload: dict[str, Any] = field(default_factory=dict)
    created_at: datetime = datetime(2026, 11, 25, 10, 0, tzinfo=UTC)


@dataclass
class FakeSandbox:
    id: str
    status: str = "busy"


@dataclass
class FakePage:
    items: list[FakeTask]
    next_cursor: str | None = None
    has_more: bool = False


class StubTasksUoW:
    def __init__(self) -> None:
        self.task = FakeTask(id="tsk_01")
        self.sandbox = FakeSandbox(id="sbx_01")
        self.step = FakeStep(id="stp_01", seq=1, tool="shell")
        self.event = FakeEvent(id="evt_01", seq=1, type="task.started")
        self.audit_records: list[tuple[str, str, str]] = []
        self.tasks = self
        self.steps = self
        self.events = SimpleNamespace(list_after_seq=self.list_after_seq)
        self.sandboxes = self
        self.audit = self

    async def paginate(self, **_kw: Any) -> FakePage:
        return FakePage(items=[self.task])

    async def get(self, task_id: str) -> FakeTask | None:
        return self.task if task_id == self.task.id else None

    async def list_by_task(self, task_id: str) -> list[Any]:
        _ = task_id
        return [self.step]

    async def list_after_seq(self, task_id: str, *, after_seq: int = 0) -> list[Any]:
        _ = (task_id, after_seq)
        return [self.event]

    async def transition(
        self, task_id: str, expected: TaskStatus, target: TaskStatus
    ) -> FakeTask | None:
        _ = expected
        if task_id == self.task.id:
            self.task.status = target.value
            return self.task
        return None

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
async def test_admin_tasks_inspect_and_kill_cleans_up_sandbox() -> None:
    uow = StubTasksUoW()
    regular = AuthenticatedUser(
        id="usr_1", email="u@example.com", name="User", role="user"
    )
    admin = AuthenticatedUser(
        id="adm_1", email="a@example.com", name="Admin", role="admin"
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
        res_403 = await client.get("/v1/admin/tasks/tsk_01/inspect")
        assert res_403.status_code == 403

        current[0] = admin
        inspect_resp = await client.get("/v1/admin/tasks/tsk_01/inspect")
        assert inspect_resp.status_code == 200
        inspect_body = inspect_resp.json()
        assert inspect_body["task"]["id"] == "tsk_01"
        assert len(inspect_body["steps"]) == 1
        assert len(inspect_body["events"]) == 1

        kill_resp = await client.post("/v1/admin/tasks/tsk_01/kill")
        assert kill_resp.status_code == 200
        assert kill_resp.json()["status"] == "cancelled"
        assert uow.task.status == "cancelled"
        assert uow.sandbox.status == "stopped"
        assert uow.audit_records == [("adm_1", "admin.kill_task", "tsk_01")]
