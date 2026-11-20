"""Integration tests for High/Critical approval pause, API/DB resolution, and resume."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, timedelta
from pathlib import Path
from typing import Any, cast

import fakeredis.aioredis as fakeredis_async
import httpx
import pytest
from fastapi import FastAPI

from apps.api.app_factory import create_app
from apps.api.deps import AuthenticatedUser, get_current_user
from packages.agent_core.approval_gate import (
    ApprovalDecisionStatus,
    ApprovalGate,
    ApprovalUowPort,
)
from packages.agent_core.runtime import AgentRuntime
from packages.agent_core.state import AgentRuntimeState
from packages.agent_core.state_machine import TaskStateMachine
from packages.agent_core.tool_dispatcher import DispatchStatus
from packages.config.settings import DatabaseSettings, Settings
from packages.contracts.common import ApprovalId, TaskId, UserId, utc_now
from packages.contracts.events.base import EventType
from packages.contracts.llm import StopReason, ToolUseBlock, Usage
from packages.contracts.task import Task, TaskMode, TaskStatus
from packages.contracts.tool import RiskLevel, ToolResult, ToolSpec
from packages.db.base import Base
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.unit_of_work import UnitOfWork
from packages.llm.providers.mock import MockProvider
from packages.tools.base import Tool, ToolContext
from packages.tools.registry import ToolRegistry
from tests.fixtures.factories import make_task_model, make_user_model, persist_model


class _DangerousDeployTool(Tool):
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="danger_deploy",
            description="Deploy production release (High risk).",
            json_schema={"type": "object", "properties": {"env": {"type": "string"}}},
            risk=RiskLevel.high,
        )

    async def run(self, args: Any, ctx: ToolContext) -> ToolResult:
        self.calls.append({"args": dict(args), "task_id": str(ctx.task_id)})
        return ToolResult(ok=True, output={"deployed": args.get("env", "prod")})


class _UtcRepo:
    def __init__(self, inner: Any) -> None:
        self._inner = inner

    @staticmethod
    def _n(row: Any) -> Any:
        ea = getattr(row, "expires_at", None) if row is not None else None
        if ea is not None and ea.tzinfo is None:
            row.expires_at = ea.replace(tzinfo=UTC)
        return row

    async def create(self, **kw: Any) -> Any:
        return self._n(await self._inner.create(**kw))

    async def get(self, eid: str) -> Any | None:
        return self._n(await self._inner.get(eid))

    async def resolve(self, aid: str, **kw: Any) -> Any:
        return self._n(await self._inner.resolve(aid, **kw))

    async def expire_due(self, *, now: Any = None) -> int:
        n = int(await self._inner.expire_due(now=now))
        self._inner.session.expire_all()
        return n


class _UtcUow:
    def __init__(self, inner: UnitOfWork) -> None:
        self._inner = inner

    async def __aenter__(self) -> _UtcUow:
        await self._inner.__aenter__()
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self._inner.__aexit__(*cast(Any, exc))

    @property
    def approvals(self) -> _UtcRepo:
        return _UtcRepo(self._inner.approvals)


@asynccontextmanager
async def _noop(_app: FastAPI) -> AsyncIterator[None]:
    yield


def _uow_fac(sf: Any) -> Any:
    return lambda: cast(
        ApprovalUowPort, _UtcUow(UnitOfWork(session_factory=sf, autocommit=True))
    )


async def _post_approval(app: FastAPI, tid: str, aid: str, approved: bool) -> int:
    tx = httpx.ASGITransport(app=app)
    body = {"content": "Decision", "approval_id": aid, "approved": approved}
    async with httpx.AsyncClient(transport=tx, base_url="http://localhost") as hc:
        r = await hc.post(f"/v1/tasks/{tid}/messages", json=body)
    return r.status_code


async def _setup(
    tmp_path: Path, name: str
) -> tuple[Any, Any, Any, FastAPI, Any, Settings]:
    dsn = f"sqlite+aiosqlite:///{tmp_path / name}"
    engine = create_db_engine(dsn)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    sf = create_session_factory(engine)
    redis = fakeredis_async.FakeRedis(decode_responses=True)
    cfg = Settings(app_env="test", db=DatabaseSettings(url=dsn))
    async with UnitOfWork(session_factory=sf, autocommit=True) as uow:
        u = make_user_model(email="approver@example.com", plan_id="pro")
        await persist_model(uow.session, u)
        row = make_task_model(user_id=u.id, status="running", mode="fast")
        await persist_model(uow.session, row)
    app = create_app(settings=cfg, lifespan=_noop, include_rate_limit=False)
    app.state.session_factory, app.state.redis = sf, redis
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        id=u.id, email=u.email, name=u.name, plan_id="pro"
    )
    return engine, sf, redis, app, row, cfg


@pytest.mark.asyncio
async def test_high_risk_tool_approval_grant_via_api_resumes_execution(
    tmp_path: Path,
) -> None:
    """High-risk tool pauses -> API grant updates DB -> resume executes tool."""
    engine, sf, redis, app, row, cfg = await _setup(tmp_path, "approve.db")
    try:
        tool = _DangerousDeployTool()
        call = ToolUseBlock(id="tu_1", name="danger_deploy", input={"env": "prod"})
        msg = {
            "content": [call],
            "stop_reason": StopReason.tool_use,
            "usage": Usage(tokens_in=20, tokens_out=10),
        }
        rt = AgentRuntime(
            settings=cfg,
            mode=TaskMode.fast,
            llm_provider=MockProvider([msg]),
            tool_registry=ToolRegistry([tool]),
        )
        tid = TaskId(row.id)
        tk = Task(
            id=tid,
            user_id=UserId(row.user_id),
            title=row.title,
            mode=TaskMode.fast,
            prompt="Deploy",
            status=TaskStatus.running,
            created_at=utc_now(),
        )
        sm = TaskStateMachine(tid, TaskStatus.running)
        ctx = ToolContext(task_id=tid, event_emitter=rt.emitter)
        paused = await rt.build_loop().run(
            AgentRuntimeState.from_task(tk),
            tool_context=ctx,
            state_machine=sm,
            skip_planning=True,
        )
        assert paused.status == TaskStatus.waiting_user and tool.calls == []

        aid = next(iter(paused.state.pending_approvals))
        gate = ApprovalGate(uow_factory=_uow_fac(sf), emitter=rt.emitter)
        await gate.request_approval(
            tid, "danger_deploy", risk=RiskLevel.high, approval_id=ApprovalId(aid)
        )
        async with UnitOfWork(session_factory=sf, autocommit=True) as uow:
            await uow.tasks.transition(
                row.id, TaskStatus.running, TaskStatus.waiting_user
            )
        assert await _post_approval(app, row.id, str(aid), True) == 200
        out = await gate.wait_for_decision(aid, state=paused.state, state_machine=sm)
        assert out.approved and out.status == ApprovalDecisionStatus.approved
        assert sm.status == TaskStatus.running

        res = await rt.tool_dispatcher.dispatch_one(
            call, ctx, state=paused.state, approved_ids=frozenset({call.id})
        )
        assert res.status == DispatchStatus.executed
        assert tool.calls == [{"args": {"env": "prod"}, "task_id": row.id}]
    finally:
        await redis.aclose()
        await close_engine(engine)


@pytest.mark.asyncio
async def test_high_risk_tool_denial_and_ttl_expiry_fail_closed(
    tmp_path: Path,
) -> None:
    """API denial and DB TTL expiry both fail closed without executing tool."""
    engine, sf, redis, app, row, cfg = await _setup(tmp_path, "deny.db")
    try:
        rt = AgentRuntime(settings=cfg, mode=TaskMode.fast)
        tool, clock = _DangerousDeployTool(), [utc_now()]
        gate = ApprovalGate(
            uow_factory=_uow_fac(sf),
            emitter=rt.emitter,
            poll_interval_s=0.01,
            now_fn=lambda: clock[0],
        )
        tid = TaskId(row.id)
        pend = await gate.request_approval(tid, "danger_deploy", risk=RiskLevel.high)
        async with UnitOfWork(session_factory=sf, autocommit=True) as uow:
            await uow.tasks.transition(
                row.id, TaskStatus.running, TaskStatus.waiting_user
            )
        assert await _post_approval(app, row.id, str(pend.approval_id), False) == 200
        deny_out = await gate.wait_for_decision(pend.approval_id)
        assert not deny_out.approved and tool.calls == []
        assert deny_out.status == ApprovalDecisionStatus.denied

        pend_exp = await gate.request_approval(
            tid, "danger_deploy", risk=RiskLevel.high, ttl_seconds=10
        )
        clock[0] = clock[0] + timedelta(seconds=20)
        exp_out = await gate.wait_for_decision(pend_exp.approval_id)
        assert not exp_out.approved and exp_out.timed_out
        assert exp_out.status == ApprovalDecisionStatus.expired
        assert any(
            e.type == EventType.approval_resolved and not e.payload["approved"]
            for e in rt.list_events(tid)
        )
    finally:
        await redis.aclose()
        await close_engine(engine)
