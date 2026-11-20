"""Update task plan via PlanPort, sync /workspace/todo.md, and emit plan_updated.

Callers: ToolExecutor, catalog.build_toolset, and agent_core tool_dispatcher.
Constraints: Enforces <= 1 in_progress item and valid TodoStatus transitions.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final

from packages import observability as obs
from packages.contracts.errors import ErrorCode
from packages.contracts.events.agent import PlanUpdated
from packages.contracts.events.base import EventType
from packages.contracts.plan import Plan, TodoItem, TodoStatus
from packages.contracts.tool import PlanPort, ToolResult, ToolSpec
from packages.tools.base import Tool, ToolContext
from packages.tools.errors import ToolExecutionError
from packages.tools.sandbox_binding import SandboxBinding
from packages.tools.todo_update.schema import TOOL_SPEC, TodoUpdateArgs

logger = obs.get_logger(__name__)

ALLOWED_TODO_TRANSITIONS: Final[dict[TodoStatus, frozenset[TodoStatus]]] = {
    TodoStatus.pending: frozenset(
        {
            TodoStatus.pending,
            TodoStatus.in_progress,
            TodoStatus.done,
            TodoStatus.blocked,
        }
    ),
    TodoStatus.in_progress: frozenset(
        {
            TodoStatus.in_progress,
            TodoStatus.done,
            TodoStatus.blocked,
            TodoStatus.pending,
        }
    ),
    TodoStatus.blocked: frozenset(
        {TodoStatus.blocked, TodoStatus.pending, TodoStatus.in_progress}
    ),
    TodoStatus.done: frozenset({TodoStatus.done}),
}

_STATUS_BOX: Final[dict[TodoStatus, str]] = {
    TodoStatus.pending: "[ ]",
    TodoStatus.in_progress: "[-]",
    TodoStatus.done: "[x]",
    TodoStatus.blocked: "[!]",
}


def render_todo_markdown(items: Sequence[TodoItem]) -> str:
    """Render ordered TodoItems into a deterministic /workspace/todo.md file."""
    lines = ["# Task Plan", ""]
    for idx, item in enumerate(items, start=1):
        box = _STATUS_BOX.get(item.status, "[ ]")
        lines.append(f"{idx}. {box} **{item.id}**: {item.text} _({item.status.value})_")
    return "\n".join(lines).rstrip() + "\n"


def validate_todo_transitions(
    previous_items: Sequence[TodoItem], next_items: Sequence[TodoItem]
) -> None:
    """Validate unique item IDs and disallow reopening completed ('done') items."""
    seen: set[str] = set()
    for item in next_items:
        if item.id in seen:
            raise ToolExecutionError(
                ErrorCode.VALIDATION_ERROR,
                f"Duplicate todo item id {item.id!r} in plan update.",
                retryable=False,
            )
        seen.add(item.id)

    prev_by_id = {item.id: item.status for item in previous_items}
    for item in next_items:
        prev_status = prev_by_id.get(item.id)
        if prev_status is None:
            continue
        allowed = ALLOWED_TODO_TRANSITIONS.get(prev_status, frozenset())
        if item.status not in allowed:
            raise ToolExecutionError(
                ErrorCode.INVALID_TRANSITION,
                (
                    f"Invalid todo transition for item {item.id!r}: "
                    f"{prev_status.value!r} -> {item.status.value!r}"
                ),
                hint="Completed ('done') todo items cannot reopen to active states.",
                retryable=False,
            )


class TodoUpdateTool(Tool):
    """Persist updated task plan items, write /workspace/todo.md, and emit event."""

    args_model = TodoUpdateArgs
    args_schema = TodoUpdateArgs

    def __init__(self, *, plan_port: PlanPort | None = None) -> None:
        self._plan_port = plan_port
        self._plans_by_task: dict[str, list[TodoItem]] = {}

    def spec(self) -> ToolSpec:
        """Return canonical ToolSpec metadata for todo_update."""
        return TOOL_SPEC

    async def run(self, args: TodoUpdateArgs, ctx: ToolContext) -> ToolResult:
        """Validate transitions, update PlanPort, write todo.md, and emit event."""
        parsed = args if isinstance(args, TodoUpdateArgs) else self.validate_args(args)
        task_key = str(ctx.task_id)
        prior_raw = ctx.extra.get("current_plan")
        if isinstance(prior_raw, Plan):
            previous_items: Sequence[TodoItem] = prior_raw.items
        else:
            previous_items = self._plans_by_task.get(task_key, ())

        try:
            validate_todo_transitions(previous_items, parsed.items)
        except ToolExecutionError as exc:
            return ToolResult(ok=False, error=exc.to_tool_error())

        plan = Plan(items=list(parsed.items))
        port = self._plan_port or ctx.plan_port
        if port is not None:
            plan = await port.update_plan(ctx.resolved_task_id, list(parsed.items))

        self._plans_by_task[task_key] = list(plan.items)
        ctx.extra["current_plan"] = plan
        todo_md = render_todo_markdown(plan.items)

        if ctx.workspace_path is not None:
            ctx.workspace_path.mkdir(parents=True, exist_ok=True)
            (ctx.workspace_path / "todo.md").write_text(todo_md, encoding="utf-8")
        if ctx.sandbox is not None:
            sandbox = SandboxBinding.from_context(ctx)
            await sandbox.write_file("todo.md", todo_md, create_dirs=True)

        if ctx.event_emitter is not None:
            payload = PlanUpdated(plan=plan).model_dump(mode="json")
            try:
                await ctx.event_emitter.emit(
                    ctx.resolved_task_id, EventType.plan_updated, payload
                )
            except Exception as exc:
                logger.warning("Failed emitting plan_updated event: %s", exc)

        return ToolResult(
            ok=True,
            output={
                "plan": plan.model_dump(mode="json"),
                "todo_path": "/workspace/todo.md",
                "todo_markdown": todo_md,
            },
        )


TOOL = TodoUpdateTool()


def build_tool() -> TodoUpdateTool:
    """Instantiate default TodoUpdateTool for catalog discovery."""
    return TodoUpdateTool()


__all__ = [
    "ALLOWED_TODO_TRANSITIONS",
    "TOOL",
    "TodoUpdateTool",
    "build_tool",
    "render_todo_markdown",
    "validate_todo_transitions",
]
