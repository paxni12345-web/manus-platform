"""Explicit task lifecycle state machine validated via ALLOWED_TASK_TRANSITIONS.

Callers: Agent loop, worker runner, approval/ask_user pause flows, and tests.
Constraints: Rejects illegal transitions; syncs atomically with TaskRepository.
"""

from __future__ import annotations

import importlib
from collections.abc import Callable
from datetime import datetime
from typing import Any, Protocol, Self, cast, runtime_checkable

from packages.contracts.common import TaskId
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.task import (
    ALLOWED_TASK_TRANSITIONS,
    TERMINAL_TASK_STATUSES,
    TaskStatus,
    can_transition_task,
)


class InvalidTransitionError(AppError):
    """Raised when attempting an illegal or conflicting task status transition."""

    def __init__(
        self,
        from_status: TaskStatus,
        to_status: TaskStatus,
        *,
        task_id: str | None = None,
        conflict: bool = False,
        message: str | None = None,
    ) -> None:
        verb = (
            f"Concurrent conflict on {task_id!r}" if conflict else "Illegal transition"
        )
        msg = message or f"{verb}: {from_status.value!r} -> {to_status.value!r}"
        details: dict[str, Any] = {
            "from": from_status.value,
            "to": to_status.value,
            "conflict": conflict,
        }
        if task_id is not None:
            details["task_id"] = task_id
        super().__init__(
            ErrorCode.INVALID_TRANSITION, msg, details=details, retryable=False
        )
        self.from_status, self.to_status = from_status, to_status
        self.task_id, self.conflict = task_id, conflict


@runtime_checkable
class TaskRepoPort(Protocol):
    """Structural repository port matching TaskRepository.transition and get."""

    async def get(self, entity_id: str) -> Any | None: ...

    async def transition(
        self,
        task_id: str,
        expected_from: TaskStatus,
        target: TaskStatus,
        *,
        sandbox_id: str | None = None,
        finished_at: datetime | None = None,
    ) -> Any | None: ...


@runtime_checkable
class TaskUowPort(Protocol):
    """Structural UnitOfWork port exposing TaskRepoPort as .tasks."""

    async def __aenter__(self) -> Self: ...
    async def __aexit__(self, *exc: object) -> None: ...
    @property
    def tasks(self) -> TaskRepoPort: ...


def _default_uow_factory() -> Callable[[], TaskUowPort]:
    return cast(
        "Callable[[], TaskUowPort]", importlib.import_module("packages.db").UnitOfWork
    )


def is_terminal_status(status: TaskStatus) -> bool:
    """Return True if status is one of done, failed, or cancelled."""
    return status in TERMINAL_TASK_STATUSES


def allowed_targets(current: TaskStatus) -> frozenset[TaskStatus]:
    """Return all valid target TaskStatus values reachable from current."""
    return ALLOWED_TASK_TRANSITIONS[current]


def can_transition(current: TaskStatus, target: TaskStatus) -> bool:
    """Return True if transitioning from current to target is permitted."""
    return can_transition_task(current, target)


def validate_transition(
    current: TaskStatus, target: TaskStatus, *, task_id: str | None = None
) -> TaskStatus:
    """Validate transition via ALLOWED_TASK_TRANSITIONS or fail."""
    if not can_transition_task(current, target):
        raise InvalidTransitionError(current, target, task_id=task_id)
    return target


_Repo = TaskRepoPort | None
_Dt = datetime | None


class TaskStateMachine:
    """Stateful lifecycle guard synchronizing loop status with TaskRepository."""

    def __init__(
        self,
        task_id: TaskId | str,
        status: TaskStatus = TaskStatus.queued,
        *,
        uow_factory: Callable[[], TaskUowPort] | None = None,
    ) -> None:
        self._task_id, self._status, self._uow_factory = (
            str(task_id),
            status,
            uow_factory,
        )

    @property
    def task_id(self) -> str:
        return self._task_id

    @property
    def status(self) -> TaskStatus:
        return self._status

    @property
    def is_terminal(self) -> bool:
        return is_terminal_status(self._status)

    @property
    def allowed_next(self) -> frozenset[TaskStatus]:
        return allowed_targets(self._status)

    def can_transition_to(self, target: TaskStatus) -> bool:
        """Return True if transitioning to target from current status is valid."""
        return can_transition(self._status, target)

    def apply_local(self, target: TaskStatus) -> TaskStatus:
        """Validate and apply a transition locally without database I/O."""
        validate_transition(self._status, target, task_id=self._task_id)
        self._status = target
        return target

    async def _persist_cas(
        self,
        repo: TaskRepoPort,
        target: TaskStatus,
        sandbox_id: str | None,
        finished_at: datetime | None,
    ) -> None:
        updated = await repo.transition(
            self._task_id,
            self._status,
            target,
            sandbox_id=sandbox_id,
            finished_at=finished_at,
        )
        if updated is None:
            raise InvalidTransitionError(
                self._status, target, task_id=self._task_id, conflict=True
            )

    async def transition(
        self,
        target: TaskStatus,
        *,
        task_repo: TaskRepoPort | None = None,
        use_default_uow: bool = False,
        sandbox_id: str | None = None,
        finished_at: datetime | None = None,
    ) -> TaskStatus:
        """Validate transition and persist atomically via task_repo or UnitOfWork."""
        validate_transition(self._status, target, task_id=self._task_id)
        if task_repo is not None:
            await self._persist_cas(task_repo, target, sandbox_id, finished_at)
        elif self._uow_factory is not None or use_default_uow:
            factory = self._uow_factory or _default_uow_factory()
            async with factory() as uow:
                await self._persist_cas(uow.tasks, target, sandbox_id, finished_at)
        self._status = target
        return target

    async def start(
        self, *, task_repo: _Repo = None, sandbox_id: str | None = None
    ) -> TaskStatus:
        """Transition task into running status."""
        return await self.transition(
            TaskStatus.running, task_repo=task_repo, sandbox_id=sandbox_id
        )

    async def pause_for_user(self, *, task_repo: _Repo = None) -> TaskStatus:
        """Transition running task to waiting_user."""
        return await self.transition(TaskStatus.waiting_user, task_repo=task_repo)

    async def complete(
        self, *, task_repo: _Repo = None, finished_at: _Dt = None
    ) -> TaskStatus:
        """Transition running task to terminal done status."""
        return await self.transition(
            TaskStatus.done, task_repo=task_repo, finished_at=finished_at
        )

    async def fail(
        self, *, task_repo: _Repo = None, finished_at: _Dt = None
    ) -> TaskStatus:
        """Transition active task to terminal failed status."""
        return await self.transition(
            TaskStatus.failed, task_repo=task_repo, finished_at=finished_at
        )

    async def cancel(
        self, *, task_repo: _Repo = None, finished_at: _Dt = None
    ) -> TaskStatus:
        """Transition active task to terminal cancelled status."""
        return await self.transition(
            TaskStatus.cancelled, task_repo=task_repo, finished_at=finished_at
        )


__all__ = [
    "ALLOWED_TASK_TRANSITIONS",
    "TERMINAL_TASK_STATUSES",
    "InvalidTransitionError",
    "TaskRepoPort",
    "TaskStateMachine",
    "TaskUowPort",
    "allowed_targets",
    "can_transition",
    "is_terminal_status",
    "validate_transition",
]
