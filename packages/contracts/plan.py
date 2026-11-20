"""Execution plan and todo-list item contracts enforced across agent loops and UI.

Callers: PlanPort, agent_core planner/plan_store, checkpoint state, and PlanUpdated.
Constraints: Plan enforces at most one TodoItem with status == 'in_progress'.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field, model_validator


class TodoStatus(StrEnum):
    """Lifecycle status for a single item in an agent task plan."""

    pending = "pending"
    in_progress = "in_progress"
    done = "done"
    blocked = "blocked"


class TodoItem(BaseModel):
    """A single actionable step inside a task's structured plan."""

    id: str = Field(min_length=1)
    text: str = Field(min_length=1)
    status: TodoStatus = TodoStatus.pending


class Plan(BaseModel):
    """Ordered todo list enforcing at most one active in_progress item."""

    items: list[TodoItem] = Field(default_factory=list)

    @model_validator(mode="after")
    def _validate_single_in_progress(self) -> Plan:
        in_progress_count = sum(
            1 for item in self.items if item.status == TodoStatus.in_progress
        )
        if in_progress_count > 1:
            raise ValueError(
                f"Plan may have at most 1 item in_progress, found {in_progress_count}"
            )
        return self


__all__ = ["Plan", "TodoItem", "TodoStatus"]
