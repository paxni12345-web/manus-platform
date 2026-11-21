"""Task domain models, execution modes, Cost Guard budget, and state transitions.

Callers: API task endpoints, worker runtime, agent_core state machine, and evals.
Constraints: Default budget is $1.00 / 80 steps / 1800s; transitions must follow table.
"""

from __future__ import annotations

from decimal import Decimal
from enum import StrEnum
from typing import Final

from pydantic import BaseModel, Field, field_validator

from packages.contracts.common import (
    FileId,
    Money,
    SandboxId,
    TaskId,
    UserId,
    UtcDateTime,
)
from packages.contracts.errors import AppError, ErrorCode


class TaskMode(StrEnum):
    """Execution depth preset controlling model selection and subagent policy."""

    fast = "fast"
    deep = "deep"


class TaskStatus(StrEnum):
    """Canonical lifecycle status of an agent task."""

    queued = "queued"
    running = "running"
    waiting_user = "waiting_user"
    done = "done"
    failed = "failed"
    cancelled = "cancelled"


ALLOWED_TASK_TRANSITIONS: Final[dict[TaskStatus, frozenset[TaskStatus]]] = {
    TaskStatus.queued: frozenset(
        {TaskStatus.running, TaskStatus.cancelled, TaskStatus.failed}
    ),
    TaskStatus.running: frozenset(
        {
            TaskStatus.waiting_user,
            TaskStatus.done,
            TaskStatus.failed,
            TaskStatus.cancelled,
        }
    ),
    TaskStatus.waiting_user: frozenset(
        {TaskStatus.queued, TaskStatus.running, TaskStatus.cancelled, TaskStatus.failed}
    ),
    TaskStatus.done: frozenset(),
    TaskStatus.failed: frozenset(),
    TaskStatus.cancelled: frozenset(),
}

TERMINAL_TASK_STATUSES: Final[frozenset[TaskStatus]] = frozenset(
    {TaskStatus.done, TaskStatus.failed, TaskStatus.cancelled}
)


def can_transition_task(current: TaskStatus, target: TaskStatus) -> bool:
    """Return True if transitioning a task from current to target is permitted."""
    return target in ALLOWED_TASK_TRANSITIONS[current]


def validate_task_transition(current: TaskStatus, target: TaskStatus) -> TaskStatus:
    """Validate task transition, raising AppError(INVALID_TRANSITION) if forbidden."""
    if not can_transition_task(current, target):
        raise AppError(
            ErrorCode.INVALID_TRANSITION,
            f"Illegal task state transition from {current.value!r} to {target.value!r}",
            details={"from": current.value, "to": target.value},
        )
    return target


class TaskBudget(BaseModel):
    """Cost Guard limits per task ($1.00 USD / 80 steps / 30 min default)."""

    max_usd: Money = Decimal("1.00")
    max_steps: int = Field(default=80, gt=0)
    max_seconds: int = Field(default=1800, gt=0)

    @field_validator("max_usd")
    @classmethod
    def _validate_positive_usd(cls, value: Decimal) -> Decimal:
        if value <= Decimal(0):
            raise ValueError("TaskBudget.max_usd must be strictly greater than 0")
        return value


class CreateTaskRequest(BaseModel):
    """Request payload for submitting a new autonomous task."""

    prompt: str = Field(min_length=1, max_length=50_000)
    attachments: list[FileId] = Field(default_factory=list)
    mode: TaskMode = TaskMode.fast
    budget: TaskBudget | None = None
    org_id: str | None = None
    template_id: str | None = None

    @field_validator("prompt")
    @classmethod
    def _validate_non_blank_prompt(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Task prompt must not be blank")
        return value


class Task(BaseModel):
    """Canonical task entity shared across DB repositories, runtime, and API."""

    id: TaskId
    user_id: UserId
    title: str
    prompt: str
    mode: TaskMode = TaskMode.fast
    status: TaskStatus = TaskStatus.queued
    budget: TaskBudget = Field(default_factory=TaskBudget)
    spent_usd: Money = Decimal(0)
    sandbox_id: SandboxId | None = None
    org_id: str | None = None
    template_id: str | None = None
    schedule_id: str | None = None
    trigger_id: str | None = None
    parent_task_id: TaskId | None = None
    created_at: UtcDateTime
    finished_at: UtcDateTime | None = None

    def can_transition_to(self, target: TaskStatus) -> bool:
        """Return True if this task can transition to target status."""
        return can_transition_task(self.status, target)


__all__ = [
    "ALLOWED_TASK_TRANSITIONS",
    "TERMINAL_TASK_STATUSES",
    "CreateTaskRequest",
    "Task",
    "TaskBudget",
    "TaskMode",
    "TaskStatus",
    "can_transition_task",
    "validate_task_transition",
]
