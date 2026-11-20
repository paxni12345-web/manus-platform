"""Unit tests for packages/tools/todo_update/tool.py (>1 in_progress, transitions)."""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.contracts.common import JsonDict, TaskId
from packages.contracts.errors import ErrorCode
from packages.contracts.events.base import EventType
from packages.contracts.plan import Plan, TodoItem
from packages.tools.base import ToolContext
from packages.tools.errors import ToolArgumentError
from packages.tools.todo_update import TodoUpdateTool


class _FakePlanPort:
    def __init__(self) -> None:
        self.saved: list[tuple[TaskId, list[TodoItem]]] = []

    async def update_plan(self, task_id: TaskId, items: list[TodoItem]) -> Plan:
        self.saved.append((task_id, list(items)))
        return Plan(items=items)


class _FakeEmitter:
    def __init__(self) -> None:
        self.events: list[tuple[TaskId, EventType, JsonDict]] = []

    async def emit(
        self, task_id: TaskId, event_type: EventType, payload: JsonDict
    ) -> None:
        self.events.append((task_id, event_type, payload))


@pytest.mark.asyncio
async def test_todo_update_rejects_multiple_in_progress_items() -> None:
    """Rejects plans containing more than one TodoItem with status='in_progress'."""
    tool = TodoUpdateTool()
    with pytest.raises(ToolArgumentError):
        tool.validate_args(
            {
                "items": [
                    {"id": "1", "text": "Step A", "status": "in_progress"},
                    {"id": "2", "text": "Step B", "status": "in_progress"},
                ]
            }
        )


@pytest.mark.asyncio
async def test_todo_update_syncs_todo_md_and_rejects_invalid_transition(
    tmp_workspace: Path,
) -> None:
    """Writes /workspace/todo.md, emits plan_updated, and blocks done -> in_progress."""
    plan_port = _FakePlanPort()
    emitter = _FakeEmitter()
    tool = TodoUpdateTool(plan_port=plan_port)
    ctx = ToolContext(
        task_id="task_todo1",
        workspace_dir=tmp_workspace,
        event_emitter=emitter,
    )

    first = await tool.run(
        tool.validate_args(
            {
                "items": [
                    {"id": "t1", "text": "Setup schema", "status": "done"},
                    {"id": "t2", "text": "Write tests", "status": "in_progress"},
                ]
            }
        ),
        ctx,
    )
    assert first.ok is True
    todo_file = tmp_workspace / "todo.md"
    assert todo_file.is_file()
    assert "[x] **t1**" in todo_file.read_text(encoding="utf-8")
    assert len(plan_port.saved) == 1
    assert emitter.events[0][1] == EventType.plan_updated

    invalid = await tool.run(
        tool.validate_args(
            {
                "items": [
                    {"id": "t1", "text": "Setup schema", "status": "in_progress"},
                    {"id": "t2", "text": "Write tests", "status": "pending"},
                ]
            }
        ),
        ctx,
    )
    assert invalid.ok is False
    assert invalid.error is not None
    assert invalid.error.code == ErrorCode.INVALID_TRANSITION
