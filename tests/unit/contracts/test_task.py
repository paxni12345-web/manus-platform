"""Unit tests for Task, TaskBudget, CreateTaskRequest, and state transitions.

Target: packages/contracts/task.py.
Constraints: Verifies Cost Guard defaults ($1.00/80/1800) and transition table.
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from pydantic import ValidationError

from packages.contracts.common import new_task_id, new_user_id, utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.task import (
    ALLOWED_TASK_TRANSITIONS,
    TERMINAL_TASK_STATUSES,
    CreateTaskRequest,
    Task,
    TaskBudget,
    TaskMode,
    TaskStatus,
    can_transition_task,
    validate_task_transition,
)


def test_task_budget_defaults_and_rejections() -> None:
    """TaskBudget defaults to $1.00 / 80 steps / 1800s and rejects <= 0 or float."""
    budget = TaskBudget()
    assert budget.max_usd == Decimal("1.00")
    assert budget.max_steps == 80
    assert budget.max_seconds == 1800

    with pytest.raises(ValidationError):
        TaskBudget(max_usd=Decimal(0))
    with pytest.raises(ValidationError):
        TaskBudget(max_usd=Decimal("-1.00"))
    with pytest.raises(ValidationError):
        TaskBudget(max_usd=1.0)  # type: ignore[arg-type]
    with pytest.raises(ValidationError):
        TaskBudget(max_steps=0)
    with pytest.raises(ValidationError):
        TaskBudget(max_seconds=-10)


def test_allowed_and_disallowed_task_transitions() -> None:
    """ALLOWED_TASK_TRANSITIONS enforces valid lifecycle edges and terminal states."""
    assert validate_task_transition(TaskStatus.queued, TaskStatus.running) == (
        TaskStatus.running
    )
    assert validate_task_transition(TaskStatus.running, TaskStatus.waiting_user) == (
        TaskStatus.waiting_user
    )
    assert validate_task_transition(TaskStatus.waiting_user, TaskStatus.queued) == (
        TaskStatus.queued
    )

    for terminal in TERMINAL_TASK_STATUSES:
        assert ALLOWED_TASK_TRANSITIONS[terminal] == frozenset()
        for target in TaskStatus:
            assert can_transition_task(terminal, target) is False

    with pytest.raises(AppError) as exc_info:
        validate_task_transition(TaskStatus.queued, TaskStatus.done)
    assert exc_info.value.code == ErrorCode.INVALID_TRANSITION


def test_create_task_request_and_task_round_trip() -> None:
    """CreateTaskRequest rejects blank prompts; Task serializes cleanly."""
    with pytest.raises(ValidationError):
        CreateTaskRequest(prompt="   ")
    with pytest.raises(ValidationError):
        CreateTaskRequest(prompt="a" * 50_001)

    req = CreateTaskRequest(prompt="Find prime numbers", mode=TaskMode.deep)
    assert req.mode == TaskMode.deep

    task = Task(
        id=new_task_id(),
        user_id=new_user_id(),
        title="Primes",
        prompt=req.prompt,
        mode=req.mode,
        created_at=utc_now(),
    )
    assert task.can_transition_to(TaskStatus.running) is True
    reloaded = Task.model_validate_json(task.model_dump_json())
    assert reloaded == task
