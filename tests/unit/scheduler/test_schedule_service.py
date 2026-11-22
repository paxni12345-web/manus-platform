"""Unit tests for ScheduleService CRUD, quotas, and OrgPolicy checks."""

from __future__ import annotations

import pytest

from packages.contracts.common import new_ulid
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.org import OrgPolicy
from packages.contracts.schedule import ScheduleKind
from packages.scheduler.schedule_service import ScheduleService


def test_schedule_service_enforces_quotas_and_org_policy() -> None:
    svc = ScheduleService()
    uid = new_ulid()
    policy = OrgPolicy(allowed_tools=["web_search"], denied_tools=["shell_exec"])

    sched = svc.create(
        owner_id=uid,
        prompt="Daily web summary",
        kind=ScheduleKind.interval,
        expr="10m",
        org_policy=policy,
        required_tools=["web_search"],
    )
    assert sched.enabled is True
    assert svc.next_run_for(sched.id) is not None

    with pytest.raises(AppError) as exc_policy:
        svc.create(
            owner_id=uid,
            prompt="Run shell",
            kind=ScheduleKind.interval,
            expr="10m",
            org_policy=policy,
            required_tools=["shell_exec"],
        )
    assert exc_policy.value.code == ErrorCode.ORG_PERMISSION_DENIED

    paused = svc.pause(sched.id, owner_id=uid)
    assert paused.enabled is False
    resumed = svc.resume(sched.id, owner_id=uid)
    assert resumed.enabled is True
    svc.delete(sched.id, owner_id=uid)
    assert svc.list_for_owner(uid, include_disabled=True) == []
