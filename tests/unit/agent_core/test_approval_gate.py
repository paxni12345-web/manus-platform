"""Unit tests for High/Critical approval gate pause, resolution, and TTL expiry."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

import pytest

from packages.agent_core.approval_gate import (
    ApprovalDecisionStatus,
    ApprovalGate,
    normalize_risk_tier,
)
from packages.agent_core.cancel_token import CancelToken, TaskCancelledError
from packages.agent_core.state import AgentRuntimeState
from packages.agent_core.state_machine import TaskStateMachine
from packages.contracts.checkpoint import PendingAsk
from packages.contracts.common import TaskId, UserId, new_task_id, new_user_id, utc_now
from packages.contracts.events.base import EventType
from packages.contracts.task import TaskMode, TaskStatus
from packages.contracts.tool import RiskLevel


@dataclass
class _FakeRow:
    id: str
    task_id: str
    action: str
    expires_at: datetime
    status: str = "pending"
    resolved_by: str | None = None


class FakeApprovalRepo:
    """In-memory ApprovalRepoPort recording approval lifecycle for unit tests."""

    def __init__(self) -> None:
        self.rows: dict[str, _FakeRow] = {}

    async def create(
        self, *, task_id: str, action: str, expires_at: datetime, **kw: Any
    ) -> _FakeRow:
        aid = str(kw.get("approval_id") or f"apr_{len(self.rows) + 1}")
        row = _FakeRow(id=aid, task_id=task_id, action=action, expires_at=expires_at)
        self.rows[aid] = row
        return row

    async def get(self, entity_id: str) -> _FakeRow | None:
        return self.rows.get(entity_id)

    async def resolve(
        self, aid: str, *, approved: bool, resolved_by: str, now: datetime | None = None
    ) -> _FakeRow:
        row = self.rows[aid]
        row.status = "approved" if approved else "denied"
        row.resolved_by = resolved_by
        return row

    async def expire_due(self, *, now: datetime | None = None) -> int:
        ref = now or utc_now()
        n = 0
        for row in self.rows.values():
            if row.status == "pending" and row.expires_at <= ref:
                row.status = "expired"
                n += 1
        return n


class _FakeEmitter:
    def __init__(self) -> None:
        self.events: list[tuple[TaskId, EventType, dict[str, Any]]] = []

    async def emit(
        self, task_id: TaskId, event_type: EventType, payload: dict[str, Any]
    ) -> None:
        self.events.append((task_id, event_type, payload))


def _make_runtime() -> tuple[TaskId, AgentRuntimeState, TaskStateMachine]:
    tid = new_task_id()
    state = AgentRuntimeState(task_id=tid, status=TaskStatus.running)
    sm = TaskStateMachine(tid, TaskStatus.running)
    return tid, state, sm


def _rt_status(state: AgentRuntimeState) -> TaskStatus:
    return state.status


def _sm_status(sm: TaskStateMachine) -> TaskStatus:
    return sm.status


def _pending_ask(state: AgentRuntimeState) -> PendingAsk | None:
    return state.pending_ask


def test_normalize_risk_tier_and_assess_policy() -> None:
    """Critical string maps to high risk and requires approval in fast/deep."""
    gate = ApprovalGate(repo=FakeApprovalRepo())
    assert normalize_risk_tier("critical") == RiskLevel.high
    assert normalize_risk_tier(RiskLevel.medium) == RiskLevel.medium

    d_crit = gate.assess_policy("critical", mode=TaskMode.fast)
    assert d_crit.requires_approval is True
    assert d_crit.risk == RiskLevel.high

    d_low = gate.assess_policy(RiskLevel.low, mode=TaskMode.deep)
    assert d_low.requires_approval is False
    assert gate.assess_policy(RiskLevel.low, force_approval=True).requires_approval


async def test_approve_flow_resumes_state_and_emits_events() -> None:
    """Request pauses state; concurrent approve resolves and resumes running."""
    repo, emitter = FakeApprovalRepo(), _FakeEmitter()
    now = utc_now()
    gate = ApprovalGate(
        repo=repo, emitter=emitter, poll_interval_s=0.01, now_fn=lambda: now
    )
    tid, state, sm = _make_runtime()
    uid: UserId = new_user_id()

    pend = await gate.request_approval(
        tid,
        "shell_exec rm -rf /tmp/old",
        risk="critical",
        state=state,
        state_machine=sm,
    )
    assert state.status == TaskStatus.waiting_user
    assert sm.status == TaskStatus.waiting_user
    assert state.pending_ask is not None
    assert state.pending_ask.approval_id == pend.approval_id
    assert emitter.events[-1][1] == EventType.approval_requested

    async def _grant() -> None:
        await asyncio.sleep(0.02)
        await gate.resolve(
            pend.approval_id,
            approved=True,
            resolved_by=uid,
            state=state,
            state_machine=sm,
        )

    t = asyncio.create_task(_grant())
    out = await gate.wait_for_decision(pend.approval_id, state=state, state_machine=sm)
    await t

    assert out.approved is True
    assert out.status == ApprovalDecisionStatus.approved
    assert out.timed_out is False
    assert out.resolved_by == str(uid)
    assert _rt_status(state) == TaskStatus.running
    assert _sm_status(sm) == TaskStatus.running
    assert _pending_ask(state) is None
    resolved_ev = [e for e in emitter.events if e[1] == EventType.approval_resolved]
    assert len(resolved_ev) == 1
    assert resolved_ev[0][2]["approved"] is True


async def test_deny_flow_returns_denied_without_resuming() -> None:
    """Explicit denial returns approved=False and does not resume waiting_user."""
    repo, emitter = FakeApprovalRepo(), _FakeEmitter()
    gate = ApprovalGate(repo=repo, emitter=emitter, poll_interval_s=0.01)
    tid, state, sm = _make_runtime()

    pend = await gate.request_approval(
        tid, "deploy_site prod", risk=RiskLevel.high, state=state, state_machine=sm
    )
    out = await gate.resolve(
        pend.approval_id,
        approved=False,
        resolved_by=new_user_id(),
        state=state,
        state_machine=sm,
    )
    assert out.approved is False
    assert out.status == ApprovalDecisionStatus.denied
    assert out.timed_out is False
    assert state.status == TaskStatus.waiting_user
    assert sm.status == TaskStatus.waiting_user
    assert emitter.events[-1][1] == EventType.approval_resolved
    assert emitter.events[-1][2]["approved"] is False


async def test_ttl_expiry_fails_closed_as_denied() -> None:
    """Expired approval requests fail closed (approved=False, timed_out=True)."""
    repo, emitter = FakeApprovalRepo(), _FakeEmitter()
    clock = [utc_now()]
    gate = ApprovalGate(
        repo=repo, emitter=emitter, poll_interval_s=0.01, now_fn=lambda: clock[0]
    )
    tid, state, sm = _make_runtime()

    pend = await gate.request_approval(
        tid, "browser_submit", ttl_seconds=10, state=state, state_machine=sm
    )
    clock[0] = clock[0] + timedelta(seconds=15)

    out = await gate.wait_for_decision(pend.approval_id, state=state, state_machine=sm)
    assert out.approved is False
    assert out.timed_out is True
    assert out.status == ApprovalDecisionStatus.expired
    assert out.reason == "approval_expired"
    assert state.status == TaskStatus.waiting_user
    assert emitter.events[-1][1] == EventType.approval_resolved
    assert emitter.events[-1][2]["approved"] is False


async def test_wait_for_decision_respects_cancel_token() -> None:
    """Cancelled token aborts approval wait promptly with TaskCancelledError."""
    gate = ApprovalGate(repo=FakeApprovalRepo(), poll_interval_s=0.01)
    tid = new_task_id()
    pend = await gate.request_approval(tid, "danger_op")
    token = CancelToken(tid)
    await token.cancel("user_aborted")
    with pytest.raises(TaskCancelledError):
        await gate.wait_for_decision(pend.approval_id, cancel_token=token)
