"""High/critical-risk approval gate managing pause, resolution, and TTL expiry.

Callers: Tool dispatcher, step_runner, task resume flows, and unit tests.
Constraints: High/critical risk requires approval; timeouts fail closed (deny).
"""

from __future__ import annotations

import asyncio
import contextlib
import importlib
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from typing import Any, Final, Protocol, Self, cast, runtime_checkable

import packages.contracts.common as _cm
import packages.security.approval_policy as _ap
from packages.agent_core.cancel_token import CancelToken
from packages.agent_core.state import AgentRuntimeState, PendingApproval
from packages.agent_core.state_machine import TaskStateMachine
from packages.contracts.checkpoint import PendingAsk
from packages.contracts.events.base import EventType
from packages.contracts.events.interaction import ApprovalRequested, ApprovalResolved
from packages.contracts.task import TaskMode, TaskStatus
from packages.contracts.tool import EventEmitterPort, RiskLevel

type _St = AgentRuntimeState | None
type _SM = TaskStateMachine | None
DEFAULT_APPROVAL_TTL_SECONDS: Final[int] = 900
SYSTEM_TIMEOUT_USER_ID: Final[_cm.UserId] = _cm.UserId("00000000000000000000000000")


class ApprovalDecisionStatus(StrEnum):
    """Terminal or pending status of an approval request."""

    pending = "pending"
    approved = "approved"
    denied = "denied"
    expired = "expired"


@dataclass(frozen=True, slots=True)
class ApprovalOutcome:
    """Resolved outcome returned after user approval, denial, or TTL expiry."""

    approval_id: _cm.ApprovalId
    status: ApprovalDecisionStatus
    approved: bool
    resolved_by: str | None = None
    timed_out: bool = False
    reason: str = ""


@runtime_checkable
class ApprovalRepoPort(Protocol):
    """Structural repository port matching ApprovalRepository methods."""

    async def create(
        self, *, task_id: str, action: str, expires_at: datetime, **kw: Any
    ) -> Any: ...
    async def get(self, entity_id: str) -> Any | None: ...
    async def resolve(
        self, aid: str, *, approved: bool, resolved_by: str, now: datetime | None = None
    ) -> Any: ...
    async def expire_due(self, *, now: datetime | None = None) -> int: ...


@runtime_checkable
class ApprovalUowPort(Protocol):
    """Structural UnitOfWork port exposing ApprovalRepoPort as .approvals."""

    async def __aenter__(self) -> Self: ...
    async def __aexit__(self, *exc: object) -> None: ...
    @property
    def approvals(self) -> ApprovalRepoPort: ...


def normalize_risk_tier(risk: RiskLevel | str) -> RiskLevel:
    """Normalize RiskLevel or string tier ('critical' maps to RiskLevel.high)."""
    if isinstance(risk, RiskLevel):
        return risk
    c = risk.strip().lower()
    return RiskLevel.high if c == "critical" else RiskLevel(c)


class ApprovalGate:
    """Coordinates approval creation, event emission, decision wait, and expiry."""

    def __init__(
        self,
        *,
        repo: ApprovalRepoPort | None = None,
        uow_factory: Callable[[], ApprovalUowPort] | None = None,
        emitter: EventEmitterPort | None = None,
        ttl_seconds: int = DEFAULT_APPROVAL_TTL_SECONDS,
        poll_interval_s: float = 0.05,
        now_fn: Callable[[], datetime] = _cm.utc_now,
    ) -> None:
        self._repo, self._uow_fac = repo, uow_factory
        self._emitter, self._now = emitter, now_fn
        self._ttl_s = max(1, int(ttl_seconds))
        self._poll_s = max(0.005, float(poll_interval_s))
        self._waiters: dict[str, asyncio.Event] = {}
        self._emitted: set[str] = set()

    def assess_policy(
        self,
        risk: RiskLevel | str,
        *,
        mode: TaskMode = TaskMode.fast,
        settings: _ap.ApprovalSettings | None = None,
        force_approval: bool = False,
    ) -> _ap.ApprovalPolicyDecision:
        """Evaluate whether risk tier requires explicit user approval."""
        tier = normalize_risk_tier(risk)
        return _ap.evaluate_approval_policy(
            tier, mode=mode, user_settings=settings, force_approval=force_approval
        )

    @contextlib.asynccontextmanager
    async def _use_repo(self) -> AsyncIterator[ApprovalRepoPort]:
        if self._repo is not None:
            yield self._repo
            return
        db = importlib.import_module("packages.db")
        fac = self._uow_fac or cast("Callable[[], ApprovalUowPort]", db.UnitOfWork)
        async with fac() as uow:
            yield uow.approvals

    async def _emit(self, tid: _cm.TaskId, et: EventType, ev: Any) -> None:
        if self._emitter is not None:
            await self._emitter.emit(tid, et, ev.model_dump(mode="json"))

    async def _finalize(
        self, aid: _cm.ApprovalId, row: Any, rt: _St, sm: _SM
    ) -> ApprovalOutcome:
        st = ApprovalDecisionStatus(str(row.status))
        ok = st == ApprovalDecisionStatus.approved
        raw_u = getattr(row, "resolved_by", None) or SYSTEM_TIMEOUT_USER_ID
        uid = _cm.UserId(str(raw_u))
        if rt is not None:
            if (ex := rt.pending_approvals.get(aid)) is not None:
                upd = {"approved": ok, "resolved_by": uid}
                rt.pending_approvals[aid] = ex.model_copy(update=upd)
            if rt.pending_ask and rt.pending_ask.approval_id == aid:
                rt.pending_ask = None
            if ok and rt.status == TaskStatus.waiting_user:
                if not rt.has_pending_approvals():
                    rt.status = TaskStatus.running
        if ok and sm is not None and sm.status == TaskStatus.waiting_user:
            await sm.start()
        if str(aid) not in self._emitted:
            self._emitted.add(str(aid))
            ev = ApprovalResolved(approval_id=aid, approved=ok, resolved_by=uid)
            tid = _cm.TaskId(str(row.task_id))
            await self._emit(tid, EventType.approval_resolved, ev)
        exp = st == ApprovalDecisionStatus.expired
        rb, rs = (None if exp else str(uid)), ("approval_expired" if exp else st.value)
        return ApprovalOutcome(aid, st, ok, rb, exp, rs)

    async def request_approval(
        self,
        task_id: _cm.TaskId | str,
        action: str,
        *,
        risk: RiskLevel | str = RiskLevel.high,
        step_id: str | None = None,
        ttl_seconds: int | None = None,
        state: _St = None,
        state_machine: _SM = None,
        approval_id: _cm.ApprovalId | None = None,
    ) -> PendingApproval:
        """Persist approval gate, transition state to waiting_user, emit event."""
        tid, r = _cm.TaskId(str(task_id)), normalize_risk_tier(risk)
        aid = approval_id or _cm.new_approval_id()
        secs = self._ttl_s if ttl_seconds is None else max(1, ttl_seconds)
        exp = self._now() + timedelta(seconds=secs)
        meta: dict[str, Any] = {"step_id": step_id, "risk": r, "approval_id": str(aid)}
        async with self._use_repo() as repo:
            await repo.create(task_id=str(tid), action=action, expires_at=exp, **meta)
        pend = PendingApproval(approval_id=aid, action=action, risk=r, expires_at=exp)
        if state is not None:
            state.status, state.pending_approvals[aid] = TaskStatus.waiting_user, pend
            q, o = f"Approval required: {action}", ["approve", "deny"]
            pa = PendingAsk(
                question=q, options=o, allow_free_text=False, approval_id=aid
            )
            state.pending_ask = pa
        if state_machine and state_machine.can_transition_to(TaskStatus.waiting_user):
            await state_machine.pause_for_user()
        ev = ApprovalRequested(approval_id=aid, action=action, risk=r, expires_at=exp)
        await self._emit(tid, EventType.approval_requested, ev)
        return pend

    async def resolve(
        self,
        approval_id: _cm.ApprovalId | str,
        *,
        approved: bool,
        resolved_by: _cm.UserId | str,
        state: _St = None,
        state_machine: _SM = None,
    ) -> ApprovalOutcome:
        """Resolve an approval request, emit ApprovalResolved, and wake waiters."""
        aid = _cm.ApprovalId(str(approval_id))
        a_s, rb, now = str(aid), str(resolved_by), self._now()
        async with self._use_repo() as repo:
            row = await repo.resolve(a_s, approved=approved, resolved_by=rb, now=now)
        out = await self._finalize(aid, row, state, state_machine)
        self._waiters.setdefault(a_s, asyncio.Event()).set()
        return out

    async def wait_for_decision(
        self,
        approval_id: _cm.ApprovalId | str,
        *,
        state: _St = None,
        state_machine: _SM = None,
        cancel_token: CancelToken | None = None,
    ) -> ApprovalOutcome:
        """Await user decision or automatic TTL expiry (failing closed as deny)."""
        aid_s, aid = str(approval_id), _cm.ApprovalId(str(approval_id))
        ev = self._waiters.setdefault(aid_s, asyncio.Event())
        while True:
            if cancel_token is not None:
                cancel_token.raise_if_cancelled()
            async with self._use_repo() as repo:
                if (row := await repo.get(aid_s)) is None:
                    raise KeyError(f"Approval {aid!r} not found")
                now = self._now()
                if row.status != "pending" or row.expires_at <= now:
                    if row.status == "pending":
                        await repo.expire_due(now=now)
                        row = await repo.get(aid_s)
                    return await self._finalize(aid, row, state, state_machine)
            ev.clear()
            rem = max(0.005, (row.expires_at - now).total_seconds())
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(ev.wait(), timeout=min(self._poll_s, rem))


__all__ = (
    "DEFAULT_APPROVAL_TTL_SECONDS SYSTEM_TIMEOUT_USER_ID ApprovalDecisionStatus "
    "ApprovalGate ApprovalOutcome ApprovalRepoPort ApprovalUowPort normalize_risk_tier"
).split()
