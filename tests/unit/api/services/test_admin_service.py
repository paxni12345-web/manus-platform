"""Unit tests for AdminService: every state-changing command records an audit entry."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pytest

from apps.api.deps import AuthenticatedUser
from apps.api.services.admin_service import AdminService
from packages.contracts.sandbox import SandboxStatus
from packages.contracts.task import TaskStatus
from packages.platform.feature_flags.service import FeatureFlagService
from packages.platform.feature_flags.store import FeatureFlagStore
from packages.platform.kill_switch import KillSwitch
from packages.platform.maintenance_mode import MaintenanceMode


@dataclass
class FakeUser:
    id: str
    email: str = "u@example.com"
    name: str = "User"
    role: str = "user"
    plan_id: str = "free"
    is_active: bool = True


@dataclass
class FakeOrg:
    id: str
    name: str = "Acme"
    slug: str = "acme"
    plan_id: str = "free"
    sso_enforced: bool = False


@dataclass
class FakeTask:
    id: str
    status: str = "running"
    sandbox_id: str | None = "sbx_1"


@dataclass
class FakeSandbox:
    id: str
    status: str = "busy"


class FakeDlq:
    async def list_entries(self, *, count: int = 50) -> list[Any]:
        _ = count
        return []

    async def replay(self, dlq_id: str, *, reset_attempt: bool = False) -> str:
        _ = (dlq_id, reset_attempt)
        return "1700000000-0"


class StubUoW:
    def __init__(self) -> None:
        self.user = FakeUser(id="usr_1")
        self.org = FakeOrg(id="org_1")
        self.task = FakeTask(id="tsk_1")
        self.sandbox = FakeSandbox(id="sbx_1")
        self.audits: list[tuple[str, str, str, dict[str, Any]]] = []
        self.users = self
        self.orgs = self
        self.tasks = self
        self.sandboxes = self
        self.audit = self

    async def get(self, item_id: str) -> Any:
        if item_id == self.user.id:
            return self.user
        if item_id == self.org.id:
            return self.org
        if item_id == self.task.id:
            return self.task
        return None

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
        _ = ip
        self.audits.append((actor, action, target, meta))


@pytest.mark.asyncio
async def test_every_admin_command_emits_audit_record() -> None:
    uow = StubUoW()
    svc = AdminService()
    admin = AuthenticatedUser(
        id="adm_1", email="admin@example.com", name="Admin", role="admin"
    )

    await svc.update_user(
        uow, admin=admin, user_id="usr_1", role="admin", plan_id="pro"
    )
    await svc.impersonate_readonly(
        uow, admin=admin, user_id="usr_1", reason="investigate ticket"
    )
    await svc.update_org(uow, admin=admin, org_id="org_1", sso_enforced=True)
    await svc.kill_task(uow, admin=admin, task_id="tsk_1", reason="runaway")
    await svc.terminate_sandbox(uow, admin=admin, sandbox_id="sbx_1", reason="cleanup")
    await svc.set_feature_flag(
        uow,
        admin=admin,
        flag_service=FeatureFlagService(FeatureFlagStore()),
        key="new_ui",
        enabled=True,
    )
    queue = {"mod_1": {"id": "mod_1", "status": "pending"}}
    await svc.decide_moderation(
        uow, admin=admin, queue=queue, item_id="mod_1", decision="approved"
    )
    await svc.set_kill_switch(
        uow, admin=admin, kill_switch=KillSwitch(), disable_new_tasks=True
    )
    await svc.set_maintenance_mode(
        uow, admin=admin, maintenance=MaintenanceMode(), enabled=True
    )
    await svc.replay_dlq(uow, admin=admin, dlq=FakeDlq(), dlq_id="1-0")

    actions = [entry[1] for entry in uow.audits]
    assert actions == [
        "admin.update_user",
        "admin.impersonate_readonly",
        "admin.update_org",
        "admin.kill_task",
        "admin.terminate_sandbox",
        "admin.set_flag",
        "admin.moderation_decision",
        "admin.kill_switch",
        "admin.maintenance_mode",
        "admin.dlq_replay",
    ]
    assert all(entry[0] == "adm_1" for entry in uow.audits)
