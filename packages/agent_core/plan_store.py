"""Persists task Plan in DB/state and synchronizes /workspace/todo.md.

Callers: todo_update tool (via PlanPort), planner, reflector, and agent loop.
Constraints: Enforces <=1 in_progress item & <=max_steps; keeps DB & todo.md in sync.
"""

from __future__ import annotations

import re
from collections.abc import Awaitable, Callable, Sequence
from pathlib import Path
from typing import Final, Protocol, runtime_checkable

from packages.agent_core.state import AgentRuntimeState
from packages.contracts.common import TaskId
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.events.agent import PlanUpdated
from packages.contracts.events.base import EventType
from packages.contracts.plan import Plan, TodoItem, TodoStatus
from packages.contracts.tool import EventEmitterPort, PlanPort

TODO_FILENAME: Final[str] = "todo.md"
DEFAULT_MAX_PLAN_STEPS: Final[int] = 12

_STATUS_TO_BOX: Final[dict[TodoStatus, str]] = {
    TodoStatus.pending: "[ ]",
    TodoStatus.in_progress: "[-]",
    TodoStatus.done: "[x]",
    TodoStatus.blocked: "[!]",
}
_BOX_TO_STATUS: Final[dict[str, TodoStatus]] = {
    " ": TodoStatus.pending,
    "-": TodoStatus.in_progress,
    "~": TodoStatus.in_progress,
    "x": TodoStatus.done,
    "X": TodoStatus.done,
    "!": TodoStatus.blocked,
}
_TODO_LINE_RE: Final[re.Pattern[str]] = re.compile(
    r"^\s*-\s*\[([ xX\-~!])\]\s*(?:`([^`]+)`\s*)?"
    r"(?:\[(pending|in_progress|done|blocked)\]\s*)?(.+?)\s*$"
)


@runtime_checkable
class PlanPersistencePort(Protocol):
    """Optional DB persistence port for saving and loading task plans."""

    async def save_plan(self, task_id: str, plan: Plan) -> None: ...
    async def load_plan(self, task_id: str) -> Plan | None: ...


TodoWriteCallback = Callable[[str, str], Awaitable[None] | None]


def validate_plan(
    items: Sequence[TodoItem] | Plan, *, max_steps: int = DEFAULT_MAX_PLAN_STEPS
) -> Plan:
    """Validate TodoItems against single-in_progress, unique-ID, and max-step rules."""
    raw_items = list(items.items if isinstance(items, Plan) else items)
    if len(raw_items) > max_steps:
        raise AppError(
            ErrorCode.VALIDATION_ERROR,
            f"Plan exceeds maximum of {max_steps} steps (got {len(raw_items)})",
        )
    seen_ids: set[str] = set()
    normalized: list[TodoItem] = []
    for idx, item in enumerate(raw_items, start=1):
        iid = item.id.strip() if item.id else f"step-{idx}"
        if iid in seen_ids:
            raise AppError(
                ErrorCode.VALIDATION_ERROR, f"Duplicate TodoItem id: {iid!r}"
            )
        seen_ids.add(iid)
        normalized.append(TodoItem(id=iid, text=item.text.strip(), status=item.status))
    try:
        return Plan(items=normalized)
    except ValueError as exc:
        raise AppError(ErrorCode.VALIDATION_ERROR, str(exc)) from exc


def render_todo_markdown(plan: Plan) -> str:
    """Render a canonical Plan into /workspace/todo.md markdown format."""
    lines = ["# Todo Plan", ""]
    if not plan.items:
        lines.append("_No active plan items._")
        return "\n".join(lines) + "\n"
    for item in plan.items:
        box = _STATUS_TO_BOX[item.status]
        lines.append(f"- {box} `{item.id}` [{item.status.value}] {item.text}")
    return "\n".join(lines) + "\n"


def parse_todo_markdown(markdown: str) -> Plan:
    """Parse /workspace/todo.md markdown back into a validated Plan contract."""
    items: list[TodoItem] = []
    for line in markdown.splitlines():
        match = _TODO_LINE_RE.match(line)
        if not match:
            continue
        marker, raw_id, explicit_status, text = match.groups()
        status = (
            TodoStatus(explicit_status)
            if explicit_status
            else _BOX_TO_STATUS.get(marker, TodoStatus.pending)
        )
        item_id = (raw_id or f"step-{len(items) + 1}").strip()
        items.append(TodoItem(id=item_id, text=text.strip(), status=status))
    return validate_plan(items)


class PlanStore(PlanPort):
    """Stores task plans in DB/memory, emits PlanUpdated, and syncs todo.md."""

    def __init__(
        self,
        *,
        workspace_root: Path | None = None,
        persistence: PlanPersistencePort | None = None,
        emitter: EventEmitterPort | None = None,
        todo_writer: TodoWriteCallback | None = None,
        max_steps: int = DEFAULT_MAX_PLAN_STEPS,
    ) -> None:
        self._workspace_root = workspace_root
        self._persistence = persistence
        self._emitter = emitter
        self._todo_writer = todo_writer
        self._max_steps = max_steps
        self._plans: dict[str, Plan] = {}

    def todo_path(self, workspace_root: Path | None = None) -> Path | None:
        """Return the resolved path to todo.md inside workspace_root if configured."""
        root = workspace_root or self._workspace_root
        if root is None:
            return None
        return root.resolve() / TODO_FILENAME

    async def _sync_todo_file(
        self, plan: Plan, *, workspace_root: Path | None = None
    ) -> str:
        content = render_todo_markdown(plan)
        path = self.todo_path(workspace_root)
        if path is not None:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        if self._todo_writer is not None:
            res = self._todo_writer(TODO_FILENAME, content)
            if res is not None:
                await res
        return content

    async def save(
        self,
        task_id: TaskId | str,
        plan: Plan | Sequence[TodoItem],
        *,
        state: AgentRuntimeState | None = None,
        workspace_root: Path | None = None,
        emit_event: bool = True,
    ) -> Plan:
        """Validate, persist in DB/memory, sync todo.md, and emit PlanUpdated."""
        tid = TaskId(str(task_id))
        validated = validate_plan(plan, max_steps=self._max_steps)
        self._plans[str(tid)] = validated.model_copy(deep=True)
        if state is not None:
            state.plan = validated.model_copy(deep=True)
        if self._persistence is not None:
            await self._persistence.save_plan(str(tid), validated)
        await self._sync_todo_file(validated, workspace_root=workspace_root)
        if emit_event and self._emitter is not None:
            payload = PlanUpdated(plan=validated).model_dump(mode="json")
            await self._emitter.emit(tid, EventType.plan_updated, payload)
        return validated

    async def update_plan(self, task_id: TaskId, items: list[TodoItem]) -> Plan:
        """Implement PlanPort.update_plan for the todo_update tool."""
        return await self.save(task_id, items)

    async def load(
        self, task_id: TaskId | str, *, workspace_root: Path | None = None
    ) -> Plan:
        """Load the current Plan from memory, DB persistence, or /workspace/todo.md."""
        tid = str(task_id)
        if tid in self._plans:
            return self._plans[tid].model_copy(deep=True)
        if self._persistence is not None:
            loaded = await self._persistence.load_plan(tid)
            if loaded is not None:
                validated = validate_plan(loaded, max_steps=self._max_steps)
                self._plans[tid] = validated
                return validated.model_copy(deep=True)
        path = self.todo_path(workspace_root)
        if path is not None and path.is_file():
            parsed = parse_todo_markdown(path.read_text(encoding="utf-8"))
            self._plans[tid] = parsed
            return parsed.model_copy(deep=True)
        return Plan()

    def read_todo_markdown(self, *, workspace_root: Path | None = None) -> str | None:
        """Read raw todo.md content from workspace_root if present."""
        path = self.todo_path(workspace_root)
        if path is not None and path.is_file():
            return path.read_text(encoding="utf-8")
        return None


__all__ = [
    "DEFAULT_MAX_PLAN_STEPS",
    "PlanPersistencePort",
    "PlanStore",
    "TODO_FILENAME",
    "parse_todo_markdown",
    "render_todo_markdown",
    "validate_plan",
]
