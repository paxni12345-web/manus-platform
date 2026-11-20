"""Unit tests for packages/agent_core/tool_dispatcher.py.

Covers: Unknown tool returning informative error block to LLM, high-risk tool pausing
for approval (waiting_user + ApprovalRequested), untrusted output wrapping, and
parallel read-only batch execution.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pydantic import BaseModel

from packages.agent_core.state import AgentRuntimeState
from packages.agent_core.tool_dispatcher import DispatchStatus, ToolDispatcher
from packages.contracts.common import StepId, TaskId, UserId, utc_now
from packages.contracts.events.base import EventType
from packages.contracts.llm import ToolUseBlock
from packages.contracts.task import Task, TaskMode, TaskStatus
from packages.contracts.tool import RiskLevel, ToolResult, ToolSpec
from packages.tools.base import Tool, ToolContext
from packages.tools.registry import ToolRegistry


class _EchoArgs(BaseModel):
    text: str = "hello"


class _ReadOnlyFetchTool(Tool):
    args_model = _EchoArgs

    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="web_fetch",
            description="Fetch web page",
            json_schema=_EchoArgs.model_json_schema(),
            risk=RiskLevel.low,
            read_only=True,
        )

    async def run(self, args: Any, ctx: ToolContext) -> ToolResult:
        echo = args if isinstance(args, _EchoArgs) else _EchoArgs.model_validate(args)
        return ToolResult(ok=True, output=f"Fetched content: {echo.text}")


class _HighRiskDeployTool(Tool):
    args_model = _EchoArgs
    requires_approval = True

    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="deploy_site",
            description="Deploy site publicly",
            json_schema=_EchoArgs.model_json_schema(),
            risk=RiskLevel.high,
            read_only=False,
        )

    async def run(self, args: Any, ctx: ToolContext) -> ToolResult:
        echo = args if isinstance(args, _EchoArgs) else _EchoArgs.model_validate(args)
        return ToolResult(ok=True, output=f"Deployed {echo.text}")


class _FakeEmitter:
    def __init__(self) -> None:
        self.emitted: list[tuple[TaskId, EventType, dict[str, Any]]] = []

    async def emit(
        self, task_id: TaskId, event_type: EventType, payload: dict[str, Any]
    ) -> None:
        self.emitted.append((task_id, event_type, payload))


def _make_ctx_and_state(
    tmp_workspace: Path, emitter: _FakeEmitter
) -> tuple[ToolContext, AgentRuntimeState]:
    tid = TaskId("01J8Z6K8M7P4R2T9W6X1Y3Z5G1")
    uid = UserId("01J8Z6K8M7P4R2T9W6X1Y3Z5G2")
    task = Task(
        id=tid,
        user_id=uid,
        title="Dispatch",
        prompt="Test",
        status=TaskStatus.running,
        created_at=utc_now(),
    )
    state = AgentRuntimeState.from_task(task)
    ctx = ToolContext(
        task_id=tid,
        step_id=StepId("01J8Z6K8M7P4R2T9W6X1Y3Z5G3"),
        user_id=uid,
        mode=TaskMode.fast,
        workspace_dir=tmp_workspace,
        event_emitter=emitter,
    )
    return ctx, state


async def test_unknown_tool_returns_informative_error_to_llm(
    tmp_workspace: Path,
) -> None:
    """Unknown tool name produces an informative error ToolResultBlock."""
    registry = ToolRegistry([_ReadOnlyFetchTool()])
    emitter = _FakeEmitter()
    ctx, state = _make_ctx_and_state(tmp_workspace, emitter)
    dispatcher = ToolDispatcher(registry, emitter=emitter)

    call = ToolUseBlock(id="call-unknown-1", name="nonexistent_magic_tool", input={})
    outcome = await dispatcher.dispatch_one(call, ctx, state=state)

    assert outcome.status == DispatchStatus.unknown_tool
    assert outcome.block.is_error is True
    assert "Unknown tool 'nonexistent_magic_tool'" in str(outcome.block.content)
    assert "web_fetch" in str(outcome.block.content)


async def test_high_risk_tool_halts_for_approval_and_sets_waiting_user(
    tmp_workspace: Path,
) -> None:
    """High-risk tools halt execution, emit ApprovalRequested, and pause state."""
    registry = ToolRegistry([_ReadOnlyFetchTool(), _HighRiskDeployTool()])
    emitter = _FakeEmitter()
    ctx, state = _make_ctx_and_state(tmp_workspace, emitter)
    dispatcher = ToolDispatcher(registry, emitter=emitter)

    call = ToolUseBlock(id="call-deploy-1", name="deploy_site", input={"text": "prod"})
    batch = await dispatcher.dispatch_batch([call], ctx, state=state)

    assert batch.halted_for_approval is True
    assert len(batch.pending_approval_ids) == 1
    assert state.status == TaskStatus.waiting_user
    assert state.has_pending_approvals() is True
    assert any(ev[1] == EventType.approval_requested for ev in emitter.emitted)
    assert batch.items[0].status == DispatchStatus.awaiting_approval
    assert batch.items[0].block.is_error is True

    resumed = await dispatcher.dispatch_one(
        call, ctx, state=state, approved_ids=frozenset({call.id})
    )
    assert resumed.status == DispatchStatus.executed
    assert resumed.block.is_error is False
    assert "Deployed prod" in str(resumed.block.content)


async def test_read_only_batch_runs_in_parallel_and_wraps_untrusted_output(
    tmp_workspace: Path,
) -> None:
    """Multiple read-only tools execute in parallel and wrap untrusted outputs."""
    registry = ToolRegistry([_ReadOnlyFetchTool()])
    emitter = _FakeEmitter()
    ctx, state = _make_ctx_and_state(tmp_workspace, emitter)
    dispatcher = ToolDispatcher(registry, emitter=emitter)

    calls = [
        ToolUseBlock(id="c1", name="web_fetch", input={"text": "page-1"}),
        ToolUseBlock(id="c2", name="web_fetch", input={"text": "page-2"}),
    ]
    batch = await dispatcher.dispatch_batch(calls, ctx, state=state)

    assert batch.executed_in_parallel is True
    assert batch.halted_for_approval is False
    assert len(batch.blocks) == 2
    for item in batch.items:
        assert item.untrusted is True
        assert '<tool_result untrusted="true"' in str(item.block.content)
