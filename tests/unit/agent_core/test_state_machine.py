"""Unit tests for packages/agent_core/state_machine.py.

Covers: Allowed transitions table, terminal status checks, InvalidTransitionError
on illegal transitions, CAS persistence via TaskRepoPort/TaskUowPort, and conflicts.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Self

import pytest

from packages.agent_core.state_machine import (
    ALLOWED_TASK_TRANSITIONS,
    TERMINAL_TASK_STATUSES,
    InvalidTransitionError,
    TaskRepoPort,
    TaskStateMachine,
    TaskUowPort,
    allowed_targets,
    can_transition,
    is_terminal_status,
    validate_transition,
)
from packages.contracts.common import new_task_id, utc_now
from packages.contracts.errors import ErrorCode
from packages.contracts.task import TaskStatus


class _FakeTaskRepo:
    def __init__(self, statuses: dict[str, TaskStatus] | None = None) -> None:
        self.statuses: dict[str, TaskStatus] = dict(statuses or {})
        self.calls: list[tuple[str, TaskStatus, TaskStatus]] = []
        self.force_conflict: bool = False

    async def get(self, entity_id: str) -> Any | None:
        return self.statuses.get(entity_id)

    async def transition(
        self,
        task_id: str,
        expected_from: TaskStatus,
        target: TaskStatus,
        *,
        sandbox_id: str | None = None,
        finished_at: datetime | None = None,
    ) -> Any | None:
        self.calls.append((task_id, expected_from, target))
        if self.force_conflict or self.statuses.get(task_id) != expected_from:
            return None
        self.statuses[task_id] = target
        return {
            "id": task_id,
            "status": target,
            "sandbox_id": sandbox_id,
            "finished_at": finished_at,
        }


class _FakeTaskUow:
    def __init__(self, repo: _FakeTaskRepo) -> None:
        self._repo = repo
        self.entered = False
        self.exited = False

    async def __aenter__(self) -> Self:
        self.entered = True
        return self

    async def __aexit__(self, *_exc: object) -> None:
        self.exited = True

    @property
    def tasks(self) -> TaskRepoPort:
        return self._repo


def test_allowed_transitions_and_terminal_statuses() -> None:
    """ALLOWED_TASK_TRANSITIONS and terminal helpers enforce lifecycle rules."""
    assert TERMINAL_TASK_STATUSES == frozenset(
        {TaskStatus.done, TaskStatus.failed, TaskStatus.cancelled}
    )
    for st in TERMINAL_TASK_STATUSES:
        assert is_terminal_status(st) is True
        assert allowed_targets(st) == frozenset()
    assert is_terminal_status(TaskStatus.running) is False
    assert can_transition(TaskStatus.queued, TaskStatus.running) is True
    assert can_transition(TaskStatus.queued, TaskStatus.done) is False
    assert ALLOWED_TASK_TRANSITIONS[TaskStatus.waiting_user] == frozenset(
        {TaskStatus.queued, TaskStatus.running, TaskStatus.cancelled, TaskStatus.failed}
    )


@pytest.mark.parametrize(
    ("current", "target"),
    [
        (TaskStatus.queued, TaskStatus.done),
        (TaskStatus.queued, TaskStatus.waiting_user),
        (TaskStatus.running, TaskStatus.queued),
        (TaskStatus.done, TaskStatus.running),
        (TaskStatus.done, TaskStatus.failed),
        (TaskStatus.failed, TaskStatus.running),
        (TaskStatus.cancelled, TaskStatus.queued),
    ],
)
def test_illegal_transition_raises_invalid_transition_error(
    current: TaskStatus, target: TaskStatus
) -> None:
    """validate_transition and apply_local reject illegal edges."""
    with pytest.raises(InvalidTransitionError) as exc_info:
        validate_transition(current, target, task_id="task-illegal")
    err = exc_info.value
    assert err.code == ErrorCode.INVALID_TRANSITION
    assert err.from_status == current
    assert err.to_status == target
    assert err.conflict is False

    sm = TaskStateMachine("task-illegal", status=current)
    with pytest.raises(InvalidTransitionError):
        sm.apply_local(target)


async def test_state_machine_lifecycle_and_uow_persistence() -> None:
    """TaskStateMachine persists valid CAS transitions through repo and UoW."""
    tid = str(new_task_id())
    repo = _FakeTaskRepo({tid: TaskStatus.queued})
    uow = _FakeTaskUow(repo)

    def uow_factory() -> TaskUowPort:
        return uow

    sm = TaskStateMachine(tid, status=TaskStatus.queued, uow_factory=uow_factory)

    assert isinstance(repo, TaskRepoPort)
    assert isinstance(uow, TaskUowPort)

    await sm.start(task_repo=repo, sandbox_id="sb-1")
    await sm.pause_for_user(task_repo=repo)
    assert sm.allowed_next == allowed_targets(TaskStatus.waiting_user)
    await sm.start()  # Uses uow_factory when task_repo is omitted
    finished = utc_now()
    await sm.complete(task_repo=repo, finished_at=finished)

    assert sm.status == TaskStatus.done
    assert sm.is_terminal is True
    assert uow.entered is True
    assert uow.exited is True
    assert repo.statuses[tid] == TaskStatus.done
    assert repo.calls == [
        (tid, TaskStatus.queued, TaskStatus.running),
        (tid, TaskStatus.running, TaskStatus.waiting_user),
        (tid, TaskStatus.waiting_user, TaskStatus.running),
        (tid, TaskStatus.running, TaskStatus.done),
    ]


async def test_cas_conflict_raises_conflict_invalid_transition() -> None:
    """DB mismatch returning None raises InvalidTransitionError(conflict=True)."""
    tid = str(new_task_id())
    repo = _FakeTaskRepo({tid: TaskStatus.cancelled})
    sm = TaskStateMachine(tid, status=TaskStatus.running)

    with pytest.raises(InvalidTransitionError) as exc_info:
        await sm.complete(task_repo=repo)

    err = exc_info.value
    assert err.code == ErrorCode.INVALID_TRANSITION
    assert err.conflict is True
    assert err.from_status == TaskStatus.running
    assert err.to_status == TaskStatus.done
    assert sm.status == TaskStatus.running

    sm2 = TaskStateMachine(tid, status=TaskStatus.running)
    await sm2.fail()
    assert sm2.status == TaskStatus.failed
    sm3 = TaskStateMachine(tid, status=TaskStatus.queued)
    await sm3.cancel()
    assert sm3.status == TaskStatus.cancelled
