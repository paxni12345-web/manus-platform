"""Unit tests for FinishValidator completeness gates and FinishTool integration."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from packages.agent_core.finish_validator import FinishValidator
from packages.contracts.common import TaskId, new_file_id, new_task_id
from packages.contracts.events.base import EventType
from packages.contracts.plan import Plan, TodoItem, TodoStatus
from packages.contracts.tool import DeliverableSpec
from packages.tools.base import ToolContext
from packages.tools.finish.schema import FinishArgs
from packages.tools.finish.tool import FinishTool


@dataclass
class _Row:
    id: str
    task_id: str
    path: str
    is_deliverable: bool = True


class _Repo:
    def __init__(self) -> None:
        self.rows: dict[tuple[str, str], _Row] = {}

    async def upsert_by_path(self, **kwargs: Any) -> _Row:
        row = _Row(
            id=str(kwargs.get("file_id") or new_file_id()),
            task_id=str(kwargs["task_id"]),
            path=str(kwargs["path"]),
            is_deliverable=bool(kwargs.get("is_deliverable", True)),
        )
        self.rows[(row.task_id, row.path)] = row
        return row

    async def mark_deliverable(self, f: str, *, is_deliverable: bool = True) -> _Row:
        for row in self.rows.values():
            if row.id == f:
                row.is_deliverable = is_deliverable
                return row
        raise KeyError(f)

    async def get_latest_by_path(self, task_id: str, path: str) -> _Row | None:
        return self.rows.get((task_id, path))


class _Emitter:
    def __init__(self) -> None:
        self.events: list[tuple[TaskId, EventType, dict[str, Any]]] = []

    async def emit(
        self, task_id: TaskId, event_type: EventType, payload: dict[str, Any]
    ) -> None:
        self.events.append((task_id, event_type, payload))


async def test_valid_finish_marks_deliverable_and_passes(tmp_workspace: Path) -> None:
    """Completed todos + non-empty deliverable + summary passes finish check."""
    (tmp_workspace / "report.md").write_text("# Done\nResults ready.", encoding="utf-8")
    repo = _Repo()
    tid = new_task_id()
    plan = Plan(
        items=[
            TodoItem(id="t1", text="Analyze", status=TodoStatus.done),
            TodoItem(id="t2", text="Write report", status=TodoStatus.done),
        ]
    )
    validator = FinishValidator(workspace_root=tmp_workspace, file_repo=repo)
    res = await validator.validate(
        tid,
        "Completed analysis and wrote report.",
        [DeliverableSpec(path="report.md", description="Final report")],
        plan=plan,
    )
    assert res.ok is True
    assert len(res.validation.deliverables) == 1
    assert res.validation.deliverables[0].is_deliverable is True
    assert repo.rows[(str(tid), "report.md")].is_deliverable is True
    assert "ready" in res.to_llm_feedback().lower()


async def test_rejects_incomplete_todos_unless_justified(tmp_workspace: Path) -> None:
    """Premature finish fails when active/pending todos remain without assumptions."""
    (tmp_workspace / "out.txt").write_text("ok", encoding="utf-8")
    plan = Plan(
        items=[
            TodoItem(id="t1", text="Gather data", status=TodoStatus.done),
            TodoItem(id="t2", text="Run benchmarks", status=TodoStatus.in_progress),
            TodoItem(id="t3", text="Polish charts", status=TodoStatus.pending),
        ]
    )
    validator = FinishValidator(
        workspace_root=tmp_workspace, plan_provider=lambda: plan
    )
    specs = [DeliverableSpec(path="out.txt", description="Output")]

    rejected = await validator.validate(new_task_id(), "Mostly done", specs)
    assert rejected.ok is False
    assert rejected.incomplete_todo_ids == ("t2", "t3")
    fb = rejected.to_llm_feedback()
    assert "t2" in fb and "t3" in fb and "assumptions" in fb

    accepted = await validator.validate(
        new_task_id(),
        "Completed core output; deferred optional polish.",
        specs,
        assumptions=["t2 and t3 deferred per user scope"],
    )
    assert accepted.ok is True


async def test_rejects_blank_summary_missing_and_empty_files(
    tmp_workspace: Path,
) -> None:
    """Blank summary, missing paths, and 0-byte deliverables fail validation."""
    (tmp_workspace / "empty.txt").write_bytes(b"")
    validator = FinishValidator(workspace_root=tmp_workspace)
    res = await validator.validate(
        new_task_id(),
        "   ",
        [
            DeliverableSpec(path="empty.txt", description="Empty"),
            DeliverableSpec(path="missing.txt", description="Missing"),
        ],
    )
    assert res.ok is False
    assert res.empty_paths == ("empty.txt",)
    assert res.validation.missing_paths == ["missing.txt"]
    fb = res.to_llm_feedback()
    assert "empty.txt" in fb and "missing.txt" in fb


async def test_finish_tool_port_integration(tmp_workspace: Path) -> None:
    """FinishTool delegates to FinishValidator via FinishPort and emits task_done."""
    (tmp_workspace / "final.md").write_text("# Result\nOK", encoding="utf-8")
    tid = new_task_id()
    emitter = _Emitter()
    validator = FinishValidator(workspace_root=tmp_workspace)
    tool = FinishTool(finish_port=validator)
    ctx = ToolContext(task_id=tid, workspace_dir=tmp_workspace, event_emitter=emitter)

    bad = await tool.run(
        FinishArgs(
            summary="Done",
            deliverables=[DeliverableSpec(path="nope.md", description="Missing")],
        ),
        ctx,
    )
    assert bad.ok is False
    assert emitter.events == []

    good = await tool.run(
        FinishArgs(
            summary="Completed report",
            deliverables=[DeliverableSpec(path="final.md", description="Final")],
        ),
        ctx,
    )
    assert good.ok is True
    assert emitter.events[-1][1] == EventType.task_done
