"""Unit tests for packages/agent_core/step_runner.py."""

from __future__ import annotations

from collections.abc import Callable
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from pydantic import BaseModel

from packages.agent_core.budget import BudgetExceededError, BudgetTracker
from packages.agent_core.cancel_token import CancelToken, TaskCancelledError
from packages.agent_core.error_recovery import ErrorRecoveryManager
from packages.agent_core.event_emitter import EventEmitter, InMemoryEventRepo
from packages.agent_core.idempotency import StepIdempotencyStore
from packages.agent_core.loop_detector import LoopDetector
from packages.agent_core.state import AgentRuntimeState
from packages.agent_core.step_runner import StepOutcome, StepRunner
from packages.agent_core.tool_dispatcher import DispatchStatus, ToolDispatcher
from packages.contracts.common import (
    FileId,
    new_task_id,
    new_ulid,
    new_user_id,
    utc_now,
)
from packages.contracts.errors import ErrorCode
from packages.contracts.events.base import EventType
from packages.contracts.files import FileRef
from packages.contracts.llm import (
    ContentBlock,
    LLMResponse,
    StopReason,
    TextBlock,
    ToolUseBlock,
    Usage,
)
from packages.contracts.task import Task, TaskBudget, TaskMode
from packages.contracts.tool import PauseSignal, RiskLevel, ToolResult, ToolSpec
from packages.llm.errors import LLMError
from packages.llm.providers.mock import MockProvider
from packages.security.approval_policy import ApprovalSettings
from packages.tools.base import Tool, ToolContext
from packages.tools.registry import ToolRegistry


class _A(BaseModel):
    value: str = ""
    question: str = ""
    summary: str = ""
    assumptions: list[str] = []


class _FnTool(Tool):
    args_model = _A

    def __init__(
        self,
        name: str,
        fn: Callable[[_A], ToolResult],
        *,
        risk: RiskLevel = RiskLevel.low,
        approval: bool = False,
    ) -> None:
        self._name, self._fn, self._risk = name, fn, risk
        self.requires_approval = approval

    def spec(self) -> ToolSpec:
        s = _A.model_json_schema()
        return ToolSpec(
            name=self._name, description=self._name, json_schema=s, risk=self._risk
        )

    async def run(self, args: Any, ctx: ToolContext) -> ToolResult:
        return self._fn(args if isinstance(args, _A) else _A.model_validate(args))


def _state(max_usd: str = "1.00") -> AgentRuntimeState:
    b = TaskBudget(max_usd=Decimal(max_usd), max_steps=10, max_seconds=300)
    t = Task(
        id=new_task_id(),
        user_id=new_user_id(),
        title="Step test",
        mode=TaskMode.fast,
        prompt="do task",
        budget=b,
        created_at=utc_now(),
    )
    return AgentRuntimeState.from_task(t)


def _mp(*calls: tuple[str, str, dict[str, Any]]) -> MockProvider:
    blks: list[ContentBlock] = [
        ToolUseBlock(id=cid, name=nm, input=inp) for cid, nm, inp in calls
    ]
    r = LLMResponse(
        content=blks,
        stop_reason=StopReason.tool_use,
        usage=Usage(tokens_in=10, tokens_out=10),
        model="claude-sonnet-4-6",
    )
    return MockProvider([r])


def _reg(*tools: Tool) -> ToolRegistry:
    r = ToolRegistry()
    for t in tools:
        r.register(t)
    return r


async def _step(
    st: AgentRuntimeState, cli: Any, disp: ToolDispatcher, **kw: Any
) -> StepOutcome:
    return await StepRunner(llm_client=cli, tool_dispatcher=disp, **kw).run_step(st)


async def test_step_runner_text_stream_and_idempotent_replay(tmp_path: Path) -> None:
    repo = InMemoryEventRepo()
    em = EventEmitter(event_repo=repo)
    prov = MockProvider(["Direct answer."], chunk_size=5)
    out = await _step(
        _state(), prov, ToolDispatcher(_reg(), emitter=em), emitter=em, stream=True
    )
    assert out.finished and out.summary == "Direct answer."
    assert out.cost_usd > Decimal("0")
    assert any(
        e.type == EventType.thought and e.payload.get("delta") for e in repo.events
    )

    seen: list[str] = []

    def _echo(a: _A) -> ToolResult:
        seen.append(a.value)
        return ToolResult(ok=True, output=f"echo:{a.value}")

    r2 = MockProvider([*_mp(("t1", "echo", {"value": "hi"}))._responses] * 2)
    disp = ToolDispatcher(_reg(_FnTool("echo", _echo)))
    runner2 = StepRunner(
        llm_client=r2, tool_dispatcher=disp, idempotency=StepIdempotencyStore()
    )
    st = _state()
    ctx = ToolContext(task_id=st.task_id, workspace_dir=tmp_path)
    o1 = await runner2.run_step(st, tool_context=ctx)
    o2 = await runner2.run_step(st, tool_context=ctx)
    assert len(seen) == 1 and not o1.replayed and o2.replayed


async def test_step_runner_finish_ask_approval_halt_and_loop() -> None:
    st = _state()
    fk: dict[str, Any] = {
        "id": FileId(new_ulid()),
        "task_id": st.task_id,
        "storage_key": "t/out.txt",
    }
    fref = FileRef(path="out.txt", size=5, mime="text/plain", is_deliverable=True, **fk)
    ps_k: dict[str, Any] = {"options": ["y", "n"], "allow_free_text": False}
    reg = _reg(
        _FnTool(
            "finish",
            lambda a: ToolResult(
                ok=True,
                output={"summary": a.summary, "assumptions": a.assumptions},
                artifacts=[fref],
            ),
        ),
        _FnTool(
            "ask_user",
            lambda a: ToolResult(
                ok=True,
                output="paused",
                pause_signal=PauseSignal(
                    reason="ask_user", question=a.question or "?", **ps_k
                ),
            ),
        ),
        _FnTool(
            "nuke",
            lambda _: ToolResult(ok=True, output="ok"),
            risk=RiskLevel.high,
            approval=True,
        ),
        _FnTool("echo", lambda a: ToolResult(ok=True, output=a.value)),
    )
    disp = ToolDispatcher(reg, approval_settings=ApprovalSettings())

    o_fin = await _step(
        st, _mp(("c1", "finish", {"summary": "All set", "assumptions": ["a1"]})), disp
    )
    assert o_fin.finished and o_fin.summary == "All set"
    assert o_fin.assumptions == ("a1",) and len(o_fin.deliverables) == 1

    o_apr = await _step(
        st, _mp(("a1", "nuke", {"value": "1"}), ("a2", "echo", {"value": "2"})), disp
    )
    assert o_apr.paused and o_apr.pause_reason == "approval_required"
    assert o_apr.dispatch_outcome is not None
    assert o_apr.dispatch_outcome.halted_for_approval
    assert o_apr.dispatch_outcome.items[1].status == DispatchStatus.denied

    o_ask = await _step(st, _mp(("q1", "ask_user", {"question": "Pick?"})), disp)
    assert o_ask.paused and o_ask.pause_reason == "ask_user"
    assert o_ask.state.pending_ask is not None
    assert o_ask.state.pending_ask.question == "Pick?"

    det = _mp(*((f"d{i}", "echo", {"value": "same"}) for i in range(4)))
    o_loop = await _step(st, det, disp, loop_detector=LoopDetector())
    assert o_loop.loop_detected is not None and o_loop.loop_detected.detected


async def test_step_runner_cancel_budget_and_llm_retry() -> None:
    st = _state(max_usd="0.0001")
    tok = CancelToken(st.task_id)
    await tok.cancel("stop")
    with pytest.raises(TaskCancelledError):
        await _step(st, MockProvider(["ok"]), ToolDispatcher(_reg()), cancel_token=tok)

    repo = InMemoryEventRepo()
    em = EventEmitter(event_repo=repo)
    exp = LLMResponse(
        content=[TextBlock(text="expensive")],
        stop_reason=StopReason.end_turn,
        usage=Usage(tokens_in=50_000, tokens_out=50_000),
        model="claude-sonnet-4-6",
    )
    bgt = BudgetTracker.from_task_budget(st.budget)
    with pytest.raises(BudgetExceededError):
        await _step(
            st, MockProvider([exp]), ToolDispatcher(_reg()), budget=bgt, emitter=em
        )
    assert any(e.type == EventType.budget_warning for e in repo.events)

    transient = LLMError(
        "rate limit", code=ErrorCode.RATE_LIMITED, provider="mock", retryable=True
    )
    out = await _step(
        _state(),
        MockProvider([transient, "Recovered"]),
        ToolDispatcher(_reg()),
        error_recovery=ErrorRecoveryManager(),
    )
    assert out.finished and out.summary == "Recovered"
