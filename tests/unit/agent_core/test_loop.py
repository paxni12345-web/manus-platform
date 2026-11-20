"""Unit tests for packages/agent_core/loop.py."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from pydantic import BaseModel

from packages.agent_core.budget import BudgetTracker
from packages.agent_core.cancel_token import CancelToken
from packages.agent_core.checkpointer import Checkpointer, InMemoryCheckpointRepo
from packages.agent_core.event_emitter import EventEmitter, InMemoryEventRepo
from packages.agent_core.loop import AgentLoop
from packages.agent_core.planner import Planner
from packages.agent_core.state import AgentRuntimeState
from packages.agent_core.step_runner import StepRunner
from packages.agent_core.tool_dispatcher import ToolDispatcher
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
    LLMResponse,
    StopReason,
    TextBlock,
    ToolUseBlock,
    Usage,
)
from packages.contracts.task import Task, TaskBudget, TaskMode, TaskStatus
from packages.contracts.tool import PauseSignal, ToolResult, ToolSpec
from packages.llm.providers.mock import MockProvider
from packages.tools.base import Tool, ToolContext
from packages.tools.registry import ToolRegistry


class _Input(BaseModel):
    text: str = ""
    summary: str = ""
    question: str = ""


class _WorkTool(Tool):
    args_model = _Input

    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="work", description="Work", json_schema=_Input.model_json_schema()
        )

    async def run(self, args: Any, ctx: ToolContext) -> ToolResult:
        a = args if isinstance(args, _Input) else _Input.model_validate(args)
        return ToolResult(ok=True, output=f"did:{a.text}")


class _FinishTool(Tool):
    args_model = _Input

    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="finish", description="Finish", json_schema=_Input.model_json_schema()
        )

    async def run(self, args: Any, ctx: ToolContext) -> ToolResult:
        a = args if isinstance(args, _Input) else _Input.model_validate(args)
        ref = FileRef(
            id=FileId(new_ulid()),
            task_id=ctx.resolved_task_id,
            path="done.md",
            size=12,
            mime="text/markdown",
            storage_key="tasks/1/done.md",
            is_deliverable=True,
        )
        return ToolResult(ok=True, output={"summary": a.summary}, artifacts=[ref])


class _AskTool(Tool):
    args_model = _Input

    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="ask_user", description="Ask", json_schema=_Input.model_json_schema()
        )

    async def run(self, args: Any, ctx: ToolContext) -> ToolResult:
        a = args if isinstance(args, _Input) else _Input.model_validate(args)
        return ToolResult(
            ok=True,
            output="waiting",
            pause_signal=PauseSignal(
                reason="ask_user",
                question=a.question or "Need info",
                allow_free_text=True,
            ),
        )


def _state(*, mode: TaskMode = TaskMode.fast, max_steps: int = 8) -> AgentRuntimeState:
    task = Task(
        id=new_task_id(),
        user_id=new_user_id(),
        title="Loop test",
        mode=mode,
        prompt="Complete multi-step work",
        budget=TaskBudget(
            max_usd=Decimal("1.00"), max_steps=max_steps, max_seconds=300
        ),
        created_at=utc_now(),
    )
    return AgentRuntimeState.from_task(task)


def _tool_resp(tid: str, name: str, inp: dict[str, Any]) -> LLMResponse:
    return LLMResponse(
        content=[
            TextBlock(text=f"calling {name}"),
            ToolUseBlock(id=tid, name=name, input=inp),
        ],
        stop_reason=StopReason.tool_use,
        usage=Usage(tokens_in=20, tokens_out=20),
        model="claude-sonnet-4-6",
    )


async def test_loop_multi_step_tool_then_finish() -> None:
    reg = ToolRegistry()
    reg.register(_WorkTool())
    reg.register(_FinishTool())
    repo = InMemoryEventRepo()
    em = EventEmitter(event_repo=repo)
    ck = Checkpointer(repo=InMemoryCheckpointRepo())
    prov = MockProvider(
        [
            _tool_resp("c1", "work", {"text": "step1"}),
            _tool_resp("c2", "finish", {"summary": "All complete"}),
        ]
    )
    sr = StepRunner(
        llm_client=prov, tool_dispatcher=ToolDispatcher(reg, emitter=em), emitter=em
    )
    loop = AgentLoop(step_runner=sr, emitter=em, checkpointer=ck)
    st = _state()
    ctx = ToolContext(task_id=st.task_id)
    res = await loop.run(st, tool_context=ctx)
    assert res.status == TaskStatus.done
    assert res.steps_executed == 2
    assert res.summary == "All complete"
    assert len(res.deliverables) == 1
    assert any(e.type == EventType.task_done for e in repo.events)


async def test_loop_max_steps_cancel_waiting_and_deep_planner() -> None:
    reg = ToolRegistry()
    reg.register(_WorkTool())
    reg.register(_AskTool())
    repo = InMemoryEventRepo()
    em = EventEmitter(event_repo=repo)
    disp = ToolDispatcher(reg, emitter=em)

    loop_max = AgentLoop(
        step_runner=StepRunner(
            llm_client=MockProvider([_tool_resp("c1", "work", {"text": "1"})]),
            tool_dispatcher=disp,
            emitter=em,
        ),
        emitter=em,
        max_steps=1,
    )
    res_max = await loop_max.run(_state(max_steps=5))
    # First step succeeds, second iteration hits step_seq >= max_steps (1)
    assert res_max.status == TaskStatus.failed
    assert res_max.error is not None and res_max.error.code == ErrorCode.QUOTA_EXCEEDED

    st_can = _state()
    tok = CancelToken(st_can.task_id)
    await tok.cancel("abort")
    loop_can = AgentLoop(
        step_runner=StepRunner(
            llm_client=MockProvider(["never"]), tool_dispatcher=disp, emitter=em
        ),
        emitter=em,
        cancel_token=tok,
    )
    res_can = await loop_can.run(
        st_can, budget=BudgetTracker.from_task_budget(st_can.budget)
    )
    assert res_can.status == TaskStatus.cancelled

    loop_ask = AgentLoop(
        step_runner=StepRunner(
            llm_client=MockProvider(
                [_tool_resp("q1", "ask_user", {"question": "Which env?"})]
            ),
            tool_dispatcher=disp,
            emitter=em,
        ),
        emitter=em,
    )
    res_ask = await loop_ask.run(_state())
    assert res_ask.status == TaskStatus.waiting_user
    assert res_ask.paused_reason == "ask_user"

    plan_json = '{"items":[{"id":"p1","text":"Investigate","status":"pending"}]}'
    deep_prov = MockProvider([plan_json, "Deep done."])
    loop_deep = AgentLoop(
        step_runner=StepRunner(llm_client=deep_prov, tool_dispatcher=disp, emitter=em),
        planner=Planner(llm_client=deep_prov),
        emitter=em,
    )
    res_deep = await loop_deep.run(_state(mode=TaskMode.deep), skip_planning=False)
    assert res_deep.status == TaskStatus.done
    assert len(res_deep.state.plan.items) == 1
