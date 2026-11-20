"""Unit tests for packages/tools/finish/tool.py (missing deliverable, pending todo)."""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.contracts.common import JsonDict, TaskId
from packages.contracts.errors import ErrorCode
from packages.contracts.events.base import EventType
from packages.contracts.plan import Plan, TodoItem, TodoStatus
from packages.tools.base import ToolContext
from packages.tools.finish import FinishTool


class _FakeEmitter:
    def __init__(self) -> None:
        self.events: list[tuple[TaskId, EventType, JsonDict]] = []

    async def emit(
        self, task_id: TaskId, event_type: EventType, payload: JsonDict
    ) -> None:
        self.events.append((task_id, event_type, payload))


@pytest.mark.asyncio
async def test_finish_fails_when_declared_deliverable_missing(
    tmp_workspace: Path,
) -> None:
    """Returns NOT_FOUND_FILE when a declared deliverable path does not exist."""
    tool = FinishTool()
    args = tool.validate_args(
        {
            "summary": "Completed report.",
            "deliverables": [
                {"path": "reports/missing.pdf", "description": "Final PDF report"}
            ],
        }
    )
    ctx = ToolContext(task_id="t_fin1", workspace_dir=tmp_workspace)

    res = await tool.run(args, ctx)
    assert res.ok is False
    assert res.error is not None
    assert res.error.code == ErrorCode.NOT_FOUND_FILE
    assert "reports/missing.pdf" in res.error.message


@pytest.mark.asyncio
async def test_finish_requires_assumptions_for_pending_todos_and_emits_task_done(
    tmp_workspace: Path,
) -> None:
    """Blocks pending todos without assumptions and emits task_done when valid."""
    report_path = tmp_workspace / "reports" / "final.md"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("# Final Report\nAll metrics verified.", encoding="utf-8")

    pending_plan = Plan(
        items=[
            TodoItem(id="1", text="Write report", status=TodoStatus.done),
            TodoItem(id="2", text="Optional benchmark", status=TodoStatus.pending),
        ]
    )
    emitter = _FakeEmitter()
    tool = FinishTool()
    ctx = ToolContext(
        task_id="t_fin2",
        workspace_dir=tmp_workspace,
        event_emitter=emitter,
        extra={"current_plan": pending_plan},
    )

    no_reason = await tool.run(
        tool.validate_args(
            {
                "summary": "Finished main report.",
                "deliverables": [
                    {"path": "reports/final.md", "description": "Markdown summary"}
                ],
            }
        ),
        ctx,
    )
    assert no_reason.ok is False
    assert no_reason.error is not None
    assert no_reason.error.code == ErrorCode.VALIDATION_ERROR
    assert len(emitter.events) == 0

    with_reason = await tool.run(
        tool.validate_args(
            {
                "summary": "Finished main report.",
                "deliverables": [
                    {"path": "reports/final.md", "description": "Markdown summary"}
                ],
                "assumptions": [
                    "Skipped optional benchmark #2 due to offline environment."
                ],
            }
        ),
        ctx,
    )
    assert with_reason.ok is True
    assert len(with_reason.artifacts) == 1
    assert with_reason.artifacts[0].is_deliverable is True
    assert with_reason.artifacts[0].path == "reports/final.md"
    assert len(emitter.events) == 1
    assert emitter.events[0][1] == EventType.task_done
