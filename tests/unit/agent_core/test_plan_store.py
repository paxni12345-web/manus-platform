"""Unit tests for packages/agent_core/plan_store.py.

Covers: Saving/loading Plan in DB persistence + /workspace/todo.md sync, verifying
identical state between store and todo.md, and enforcing <=1 in_progress invariant.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from packages.agent_core.plan_store import (
    PlanStore,
    parse_todo_markdown,
    render_todo_markdown,
    validate_plan,
)
from packages.agent_core.state import AgentRuntimeState
from packages.contracts.common import TaskId, UserId, utc_now
from packages.contracts.errors import AppError
from packages.contracts.events.base import EventType
from packages.contracts.plan import Plan, TodoItem, TodoStatus
from packages.contracts.task import Task


class _FakePlanPersistence:
    def __init__(self) -> None:
        self.saved: dict[str, Plan] = {}

    async def save_plan(self, task_id: str, plan: Plan) -> None:
        self.saved[task_id] = plan.model_copy(deep=True)

    async def load_plan(self, task_id: str) -> Plan | None:
        return self.saved.get(task_id)


class _FakeEmitter:
    def __init__(self) -> None:
        self.events: list[tuple[TaskId, EventType, dict[str, Any]]] = []

    async def emit(
        self, task_id: TaskId, event_type: EventType, payload: dict[str, Any]
    ) -> None:
        self.events.append((task_id, event_type, payload))


async def test_plan_store_syncs_db_and_workspace_todo_md(tmp_workspace: Path) -> None:
    """PlanStore.update_plan keeps DB, runtime state, and todo.md identical."""
    tid = TaskId("01J8Z6K8M7P4R2T9W6X1Y3Z5C1")
    task = Task(
        id=tid,
        user_id=UserId("01J8Z6K8M7P4R2T9W6X1Y3Z5C2"),
        title="Sync Test",
        prompt="ทดสอบการซิงค์แผน",
        created_at=utc_now(),
    )
    state = AgentRuntimeState.from_task(task)
    db_port = _FakePlanPersistence()
    emitter = _FakeEmitter()
    store = PlanStore(
        workspace_root=tmp_workspace, persistence=db_port, emitter=emitter
    )

    items = [
        TodoItem(id="step-1", text="รวบรวมข้อมูล", status=TodoStatus.done),
        TodoItem(id="step-2", text="วิเคราะห์และสรุปผล", status=TodoStatus.in_progress),
        TodoItem(id="step-3", text="ตรวจทานรายงาน", status=TodoStatus.pending),
    ]
    saved = await store.save(tid, items, state=state)

    todo_file = tmp_workspace / "todo.md"
    assert todo_file.is_file()
    parsed_from_disk = parse_todo_markdown(todo_file.read_text(encoding="utf-8"))
    loaded_from_db = await db_port.load_plan(str(tid))

    assert saved == parsed_from_disk
    assert loaded_from_db == parsed_from_disk
    assert state.plan == parsed_from_disk
    assert len(emitter.events) == 1
    assert emitter.events[0][1] == EventType.plan_updated


async def test_plan_store_enforces_single_in_progress_and_max_steps(
    tmp_workspace: Path,
) -> None:
    """validate_plan and PlanStore reject >1 in_progress item or >max_steps items."""
    store = PlanStore(workspace_root=tmp_workspace, max_steps=4)
    tid = TaskId("01J8Z6K8M7P4R2T9W6X1Y3Z5C3")

    with pytest.raises(AppError, match="in_progress"):
        await store.update_plan(
            tid,
            [
                TodoItem(id="s1", text="One", status=TodoStatus.in_progress),
                TodoItem(id="s2", text="Two", status=TodoStatus.in_progress),
            ],
        )

    with pytest.raises(AppError, match="maximum of 4 steps"):
        validate_plan(
            [TodoItem(id=f"s{i}", text=f"Step {i}") for i in range(5)], max_steps=4
        )

    empty_md = render_todo_markdown(Plan())
    assert parse_todo_markdown(empty_md).items == []
