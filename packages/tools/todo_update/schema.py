"""Argument schema and ToolSpec metadata for the todo_update tool.

Callers: packages/tools/todo_update/tool.py, tool registry, and schema utilities.
Constraints: Reuses Plan/TodoItem contracts; enforces <= 1 in_progress item.
"""

from __future__ import annotations

from typing import Final

from pydantic import BaseModel, ConfigDict, Field, model_validator

from packages.contracts.plan import Plan, TodoItem, TodoStatus
from packages.contracts.tool import RiskLevel, ToolSpec

TOOL_NAME: Final[str] = "todo_update"
TOOL_DESCRIPTION: Final[str] = (
    "Replace the task's structured todo plan and sync /workspace/todo.md. "
    "At most one item may have status='in_progress' at any time."
)
TOOL_RISK: Final[RiskLevel] = RiskLevel.low
TOOL_TIMEOUT_S: Final[int] = 15
TOOL_READ_ONLY: Final[bool] = False


class TodoUpdateArgs(BaseModel):
    """Validated arguments for updating the ordered task plan items."""

    model_config = ConfigDict(extra="forbid")

    items: list[TodoItem] = Field(
        description=(
            "Complete ordered list of TodoItem steps (at most one 'in_progress')."
        ),
    )

    @model_validator(mode="after")
    def _validate_plan_invariants(self) -> TodoUpdateArgs:
        Plan(items=self.items)
        return self


def build_tool_spec() -> ToolSpec:
    """Build the canonical ToolSpec for todo_update."""
    return ToolSpec(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        json_schema=TodoUpdateArgs.model_json_schema(),
        risk=TOOL_RISK,
        timeout_s=TOOL_TIMEOUT_S,
        read_only=TOOL_READ_ONLY,
    )


TOOL_SPEC: Final[ToolSpec] = build_tool_spec()

__all__ = [
    "TOOL_DESCRIPTION",
    "TOOL_NAME",
    "TOOL_READ_ONLY",
    "TOOL_RISK",
    "TOOL_SPEC",
    "TOOL_TIMEOUT_S",
    "TodoItem",
    "TodoStatus",
    "TodoUpdateArgs",
    "build_tool_spec",
]
