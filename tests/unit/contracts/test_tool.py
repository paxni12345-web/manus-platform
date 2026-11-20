"""Unit tests for ToolSpec, ToolResult invariants, and all 6 Protocol ports.

Target: packages/contracts/tool.py.
Constraints: Enforces ok=False -> error required and validates all ADR-002 ports.
"""

from __future__ import annotations

import asyncio

import pytest
from pydantic import ValidationError

from packages.contracts.common import JsonDict, TaskId, new_task_id, new_user_id
from packages.contracts.errors import ErrorCode
from packages.contracts.events.base import EventType
from packages.contracts.plan import Plan, TodoItem, TodoStatus
from packages.contracts.tool import (
    AuditSink,
    DeliverableSpec,
    EventEmitterPort,
    FinishPort,
    FinishValidation,
    PauseSignal,
    PlanPort,
    RiskLevel,
    SubagentOutcome,
    SubagentPort,
    ToolError,
    ToolResult,
    ToolSpec,
    UsageSink,
)
from packages.contracts.usage import UsageRecord


def test_tool_result_requires_error_when_not_ok() -> None:
    """ToolResult(ok=False) must raise ValidationError if error is omitted."""
    with pytest.raises(ValidationError, match="ToolError"):
        ToolResult(ok=False, output="failed")

    err_res = ToolResult(
        ok=False,
        error=ToolError(
            code=ErrorCode.TOOL_TIMEOUT,
            message="Command exceeded 60s",
            hint="Use background=True",
            retryable=True,
        ),
    )
    assert err_res.ok is False
    assert err_res.error is not None
    assert err_res.error.retryable is True


def test_tool_spec_pause_signal_and_deliverable_validation() -> None:
    """ToolSpec validates positive timeout; DeliverableSpec blocks path traversal."""
    spec = ToolSpec(
        name="web_search",
        description="Search the public web",
        json_schema={"type": "object", "properties": {"query": {"type": "string"}}},
        risk=RiskLevel.low,
        timeout_s=30,
        read_only=True,
    )
    assert spec.read_only is True

    ok_pause = ToolResult(
        ok=True,
        pause_signal=PauseSignal(reason="ask_user", question="Which format?"),
    )
    assert ok_pause.pause_signal is not None

    with pytest.raises(ValidationError):
        DeliverableSpec(path="../escape.txt", description="Invalid")
    assert DeliverableSpec(path="out/report.pdf", description="Final").path == (
        "out/report.pdf"
    )


class _StubEmitter:
    async def emit(
        self, task_id: TaskId, event_type: EventType, payload: JsonDict
    ) -> None:
        _ = (task_id, event_type, payload)


class _StubPlanPort:
    async def update_plan(self, task_id: TaskId, items: list[TodoItem]) -> Plan:
        _ = task_id
        return Plan(items=items)


class _StubSubagentPort:
    async def spawn(
        self,
        role: str,
        instruction: str,
        tools: list[str] | None,
        max_steps: int | None,
    ) -> SubagentOutcome:
        _ = (instruction, tools, max_steps)
        return SubagentOutcome(role=role, summary="Completed research")


class _StubFinishPort:
    async def validate_and_finalize(
        self,
        task_id: TaskId,
        summary: str,
        deliverables: list[DeliverableSpec],
        assumptions: list[str],
    ) -> FinishValidation:
        _ = (task_id, summary, deliverables, assumptions)
        return FinishValidation(ok=True)


class _StubAuditSink:
    async def record(
        self, actor: str, action: str, target: str, meta: JsonDict, ip: str | None
    ) -> None:
        _ = (actor, action, target, meta, ip)


class _StubUsageSink:
    async def record_usage(self, record: UsageRecord) -> None:
        _ = record


def test_all_six_dependency_inversion_protocol_ports_are_runtime_checkable() -> None:
    """All 6 ADR-002 Protocol ports satisfy isinstance checks and async calls."""
    emitter = _StubEmitter()
    plan_port = _StubPlanPort()
    subagent_port = _StubSubagentPort()
    finish_port = _StubFinishPort()
    audit_sink = _StubAuditSink()
    usage_sink = _StubUsageSink()

    assert isinstance(emitter, EventEmitterPort)
    assert isinstance(plan_port, PlanPort)
    assert isinstance(subagent_port, SubagentPort)
    assert isinstance(finish_port, FinishPort)
    assert isinstance(audit_sink, AuditSink)
    assert isinstance(usage_sink, UsageSink)

    async def _exercise() -> None:
        tid = new_task_id()
        await emitter.emit(tid, EventType.thought, {"delta": "x"})
        plan = await plan_port.update_plan(
            tid, [TodoItem(id="1", text="Do", status=TodoStatus.in_progress)]
        )
        assert len(plan.items) == 1
        outcome = await subagent_port.spawn("researcher", "go", None, 5)
        assert outcome.ok is True
        fin = await finish_port.validate_and_finalize(tid, "done", [], [])
        assert fin.ok is True
        await audit_sink.record("u1", "create", "task", {}, None)
        await usage_sink.record_usage(UsageRecord(user_id=new_user_id(), task_id=tid))

    asyncio.run(_exercise())
