"""Unit tests for packages/agent_core/planner.py.

Covers: Skipping planning for simple queries in fast mode, generating plans via LLM
for complex tasks, enforcing <=max_steps cap and <=1 in_progress item.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from packages.agent_core.plan_store import PlanStore
from packages.agent_core.planner import (
    Planner,
    parse_plan_output,
    should_skip_planning,
)
from packages.agent_core.state import AgentRuntimeState
from packages.contracts.common import TaskId, UserId, utc_now
from packages.contracts.llm import (
    LLMRequest,
    LLMResponse,
    StopReason,
    TextBlock,
    Usage,
)
from packages.contracts.plan import TodoStatus
from packages.contracts.task import Task, TaskMode


class _StubPlannerLLM:
    def __init__(self, responses: list[LLMResponse] | None = None) -> None:
        self.responses = list(responses or [])
        self.requests: list[LLMRequest] = []

    async def chat(self, request: LLMRequest, **_kwargs: Any) -> LLMResponse:
        self.requests.append(request)
        return self.responses.pop(0)


def _make_state(prompt: str, mode: TaskMode = TaskMode.fast) -> AgentRuntimeState:
    task = Task(
        id=TaskId("01J8Z6K8M7P4R2T9W6X1Y3Z5D1"),
        user_id=UserId("01J8Z6K8M7P4R2T9W6X1Y3Z5D2"),
        title="Planner Task",
        prompt=prompt,
        mode=mode,
        created_at=utc_now(),
    )
    return AgentRuntimeState.from_task(task)


async def test_simple_query_skips_planning_in_fast_mode() -> None:
    """Direct single-step questions in fast mode skip planning without calling LLM."""
    assert should_skip_planning("2 + 2 เท่ากับเท่าไร", mode=TaskMode.fast) is True
    assert (
        should_skip_planning("What is the capital of Japan?", mode=TaskMode.fast)
        is True
    )
    assert should_skip_planning("2 + 2 เท่ากับเท่าไร", mode=TaskMode.deep) is False

    stub_llm = _StubPlannerLLM()
    state = _make_state("วันนี้อากาศเป็นอย่างไร", mode=TaskMode.fast)
    planner = Planner(llm_client=stub_llm)
    plan = await planner.create_plan(state)
    assert plan.items == []
    assert len(stub_llm.requests) == 0


async def test_complex_task_generates_plan_capped_at_max_steps(
    tmp_workspace: Path,
) -> None:
    """Complex tasks invoke planner LLM, cap steps, and keep <=1 in_progress."""
    raw_items = [
        {"id": f"step-{i}", "text": f"ขั้นตอนที่ {i}", "status": "in_progress"}
        for i in range(1, 16)
    ]
    stub_llm = _StubPlannerLLM(
        [
            LLMResponse(
                model="claude-opus-4-6",
                content=[
                    TextBlock(text=f"```json\n{json.dumps({'items': raw_items})}\n```")
                ],
                stop_reason=StopReason.end_turn,
                usage=Usage(tokens_in=50, tokens_out=80),
            )
        ]
    )

    prompt = "ค้นหาและวิเคราะห์ข้อมูลหุ้นกลุ่มพลังงาน พร้อมสร้างรายงานสรุปและรันทดสอบ"
    state = _make_state(prompt, mode=TaskMode.deep)
    store = PlanStore(workspace_root=tmp_workspace)
    planner = Planner(llm_client=stub_llm, plan_store=store)

    plan = await planner.create_plan(state, max_steps=8)
    assert len(plan.items) == 8
    in_prog = [item for item in plan.items if item.status == TodoStatus.in_progress]
    assert len(in_prog) == 1
    assert in_prog[0].id == "step-1"
    assert (tmp_workspace / "todo.md").is_file()


def test_parse_plan_output_supports_bullet_lines() -> None:
    """parse_plan_output converts numbered/bullet lists and caps steps."""
    bullets = "\n".join(f"{i}. Step item {i}" for i in range(1, 10))
    plan = parse_plan_output(bullets, max_steps=5, start_first_item=True)
    assert len(plan.items) == 5
    assert plan.items[0].status == TodoStatus.in_progress
    assert all(i.status == TodoStatus.pending for i in plan.items[1:])
