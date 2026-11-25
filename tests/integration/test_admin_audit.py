"""Offline integration tests verifying every admin mutation emits an audit log."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pytest

from apps.api.deps import AuthenticatedUser
from apps.api.services.admin_service import AdminService
from packages.contracts.task import TaskStatus
from packages.platform.feature_flags.service import FeatureFlagService
from packages.platform.feature_flags.store import FeatureFlagStore
from packages.platform.kill_switch import KillSwitch
from packages.platform.maintenance_mode import MaintenanceMode


@dataclass
class FakeAuditRepo:
    entries: list[dict[str, Any]] = field(default_factory=list)

    async def record(
        self,
        actor_id: str,
        action: str,
        target: str,
        meta: dict[str, Any],
        ip: str | None = None,
    ) -> None:
        self.entries.append(
            {
                "actor_id": actor_id,
                "action": action,
                "target": target,
                "meta": meta,
                "ip": ip,
            }
        )


@dataclass
class FakeDictRepo:
    items: dict[str, dict[str, Any]] = field(default_factory=dict)

    async def get(self, item_id: str) -> dict[str, Any] | None:
        return self.items.get(item_id)


@dataclass
class FakeTask:
    id: str
    status: TaskStatus
    sandbox_id: str | None = None


@dataclass
class FakeTaskRepo:
    items: dict[str, FakeTask] = field(default_factory=dict)

    async def get(self, item_id: str) -> FakeTask | None:
        return self.items.get(item_id)

    async def transition(
        self, task_id: str, expected: TaskStatus, new_status: TaskStatus
    ) -> FakeTask | None:
        task = self.items.get(task_id)
        if task is not None and task.status == expected:
            task.status = new_status
        return task


@dataclass
class FakeSandboxRepo:
    items: dict[str, dict[str, Any]] = field(default_factory=dict)

    async def set_status(self, sandbox_id: str, status: Any) -> dict[str, Any] | None:
        sbx = self.items.get(sandbox_id)
        if sbx is not None:
            sbx["status"] = status
        return sbx


@dataclass
class FakeDlq:
    replayed: list[tuple[str, bool]] = field(default_factory=list)

    async def list_entries(self, *, count: int = 50) -> list[Any]:
        _ = count
        return []

    async def replay(self, dlq_id: str, *, reset_attempt: bool = False) -> str:
        self.replayed.append((dlq_id, reset_attempt))
        return "stream-999"


@dataclass
class FakeUow:
    audit: FakeAuditRepo = field(default_factory=FakeAuditRepo)
    users: FakeDictRepo = field(default_factory=FakeDictRepo)
    orgs: FakeDictRepo = field(default_factory=FakeDictRepo)
    tasks: FakeTaskRepo = field(default_factory=FakeTaskRepo)
    sandboxes: FakeSandboxRepo = field(default_factory=FakeSandboxRepo)


@pytest.mark.integration
async def test_every_admin_action_writes_audit_record() -> None:
    """Every mutating AdminService call records an audit entry with actor and action."""
    admin = AuthenticatedUser(
        id="adm_1", email="adm@manus.test", name="Admin", role="admin"
    )
    uow = FakeUow(
        users=FakeDictRepo(
            {"u_1": {"id": "u_1", "role": "user", "plan_id": "free", "is_active": True}}
        ),
        orgs=FakeDictRepo(
            {
                "org_1": {
                    "id": "org_1",
                    "name": "Acme",
                    "plan_id": "pro",
                    "sso_enforced": False,
                }
            }
        ),
        tasks=FakeTaskRepo({"t_1": FakeTask(id="t_1", status=TaskStatus.running)}),
        sandboxes=FakeSandboxRepo({"sbx_1": {"id": "sbx_1", "status": "ready"}}),
    )
    svc = AdminService()
    flag_svc = FeatureFlagService(FeatureFlagStore())
    ks = KillSwitch()
    maint = MaintenanceMode()
    dlq = FakeDlq()

    await svc.update_user(uow, admin=admin, user_id="u_1", plan_id="pro", ip="10.0.0.5")
    await svc.impersonate_readonly(
        uow, admin=admin, user_id="u_1", reason="support ticket #12"
    )
    await svc.update_org(uow, admin=admin, org_id="org_1", sso_enforced=True)
    await svc.kill_task(uow, admin=admin, task_id="t_1", reason="runaway")
    await svc.terminate_sandbox(uow, admin=admin, sandbox_id="sbx_1", reason="cleanup")
    await svc.set_feature_flag(
        uow, admin=admin, flag_service=flag_svc, key="wide_v2", enabled=True
    )
    await svc.set_kill_switch(
        uow, admin=admin, kill_switch=ks, disable_new_tasks=True, reason="incident"
    )
    await svc.set_maintenance_mode(
        uow, admin=admin, maintenance=maint, enabled=True, message="upgrade"
    )
    await svc.replay_dlq(uow, admin=admin, dlq=dlq, dlq_id="dlq_1", reset_attempt=True)

    actions = [e["action"] for e in uow.audit.entries]
    assert actions == [
        "admin.update_user",
        "admin.impersonate_readonly",
        "admin.update_org",
        "admin.kill_task",
        "admin.terminate_sandbox",
        "admin.set_flag",
        "admin.kill_switch",
        "admin.maintenance_mode",
        "admin.dlq_replay",
    ]
    assert all(e["actor_id"] == "adm_1" for e in uow.audit.entries)
    assert uow.audit.entries[0]["ip"] == "10.0.0.5"
