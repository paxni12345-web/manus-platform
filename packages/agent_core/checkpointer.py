"""Versioned checkpoint persistence, migration, and runtime state restoration.

Callers: Agent loop, step_runner, pause/resume handlers, and worker runner.
Constraints: Uses UnitOfWork/CheckpointRepoPort abstraction; zero apps.* imports.
"""

from __future__ import annotations

import importlib
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from types import TracebackType
from typing import Any, Protocol, Self, cast, runtime_checkable

from packages.agent_core.state import AgentRuntimeState
from packages.contracts.checkpoint import (
    CURRENT_STATE_VERSION,
    AgentStateSnapshot,
    Checkpoint,
    migrate_checkpoint,
)
from packages.contracts.common import TaskId, utc_now
from packages.contracts.task import Task, TaskBudget, TaskMode


@runtime_checkable
class CheckpointRepoPort(Protocol):
    """Structural repository port matching CheckpointRepository methods."""

    async def save(
        self,
        *,
        task_id: str,
        step_seq: int,
        state: dict[str, Any],
        state_version: int = CURRENT_STATE_VERSION,
    ) -> Any:
        """Persist or upsert a checkpoint snapshot at (task_id, step_seq)."""

    async def load_by_seq(self, task_id: str, step_seq: int) -> Any | None:
        """Load checkpoint row for task_id at exact step_seq."""

    async def load_latest(self, task_id: str) -> Any | None:
        """Load newest checkpoint row by step_seq for task_id."""

    async def prune(self, task_id: str, *, keep_last: int = 5) -> int:
        """Delete older checkpoints leaving keep_last newest rows."""


@runtime_checkable
class CheckpointUowPort(Protocol):
    """Structural UnitOfWork port exposing CheckpointRepoPort as .checkpoints."""

    async def __aenter__(self) -> Self:
        """Enter async transaction context."""

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        """Commit or roll back on context exit."""

    @property
    def checkpoints(self) -> CheckpointRepoPort:
        """Return checkpoint repository bound to this transaction."""


@dataclass
class _StoredCheckpoint:
    task_id: str
    step_seq: int
    state_version: int
    state: dict[str, Any]
    created_at: datetime = field(default_factory=utc_now)


class InMemoryCheckpointRepo:
    """In-memory CheckpointRepoPort implementation for tests and local runs."""

    def __init__(self) -> None:
        self._rows: dict[tuple[str, int], _StoredCheckpoint] = {}

    async def save(
        self,
        *,
        task_id: str,
        step_seq: int,
        state: dict[str, Any],
        state_version: int = CURRENT_STATE_VERSION,
    ) -> _StoredCheckpoint:
        """Persist or overwrite a checkpoint snapshot in memory."""
        row = _StoredCheckpoint(
            task_id=task_id,
            step_seq=step_seq,
            state_version=state_version,
            state=dict(state),
        )
        self._rows[(task_id, step_seq)] = row
        return row

    async def load_by_seq(
        self, task_id: str, step_seq: int
    ) -> _StoredCheckpoint | None:
        """Return stored checkpoint at exact (task_id, step_seq), or None."""
        return self._rows.get((task_id, step_seq))

    async def load_latest(self, task_id: str) -> _StoredCheckpoint | None:
        """Return newest stored checkpoint for task_id by step_seq, or None."""
        matching = [r for (tid, _), r in self._rows.items() if tid == task_id]
        return max(matching, key=lambda r: r.step_seq) if matching else None

    async def prune(self, task_id: str, *, keep_last: int = 5) -> int:
        """Remove older checkpoints beyond keep_last and return deleted count."""
        seqs = sorted(
            (seq for (tid, seq) in self._rows if tid == task_id), reverse=True
        )
        to_delete = seqs if keep_last <= 0 else seqs[keep_last:]
        for seq in to_delete:
            del self._rows[(task_id, seq)]
        return len(to_delete)


def _default_uow_factory() -> Callable[[], CheckpointUowPort]:
    db_mod = importlib.import_module("packages.db")
    return cast("Callable[[], CheckpointUowPort]", db_mod.UnitOfWork)


def _row_to_checkpoint(row: Any) -> Checkpoint:
    if isinstance(row, Mapping):
        raw = dict(row)
    else:
        raw = {
            "task_id": row.task_id,
            "step_seq": row.step_seq,
            "state_version": row.state_version,
            "state": row.state,
            "created_at": getattr(row, "created_at", None),
        }
    created = raw.get("created_at")
    if isinstance(created, datetime) and created.tzinfo is None:
        raw["created_at"] = created.replace(tzinfo=UTC)
    return migrate_checkpoint(raw)


class Checkpointer:
    """Saves, migrates, loads, and prunes versioned Checkpoint snapshots."""

    def __init__(
        self,
        *,
        repo: CheckpointRepoPort | None = None,
        uow_factory: Callable[[], CheckpointUowPort] | None = None,
        default_keep_last: int | None = None,
    ) -> None:
        self._repo = repo
        self._uow_factory = uow_factory
        self._default_keep_last = default_keep_last

    async def _with_repo(self, op: Callable[[CheckpointRepoPort], Any]) -> Any:
        if self._repo is not None:
            return await op(self._repo)
        factory = self._uow_factory or _default_uow_factory()
        async with factory() as uow:
            return await op(uow.checkpoints)

    async def save(
        self,
        state: AgentRuntimeState | AgentStateSnapshot,
        *,
        step_seq: int | None = None,
        prune_keep_last: int | None = None,
    ) -> Checkpoint:
        """Convert runtime state to snapshot, persist Checkpoint, optionally prune."""
        snap = state.to_snapshot() if isinstance(state, AgentRuntimeState) else state
        seq = step_seq if step_seq is not None else snap.step_seq
        if snap.step_seq != seq:
            snap = snap.model_copy(update={"step_seq": seq})
        keep = (
            prune_keep_last if prune_keep_last is not None else self._default_keep_last
        )

        async def _op(repo: CheckpointRepoPort) -> Any:
            row = await repo.save(
                task_id=str(snap.task_id),
                step_seq=seq,
                state=snap.model_dump(mode="json"),
                state_version=CURRENT_STATE_VERSION,
            )
            if keep is not None and keep >= 0:
                await repo.prune(str(snap.task_id), keep_last=keep)
            return row

        row = await self._with_repo(_op)
        return _row_to_checkpoint(row)

    async def load_latest(self, task_id: TaskId | str) -> Checkpoint | None:
        """Load and migrate the newest Checkpoint for task_id, or return None."""
        row = await self._with_repo(lambda r: r.load_latest(str(task_id)))
        return _row_to_checkpoint(row) if row is not None else None

    async def load_by_seq(
        self, task_id: TaskId | str, step_seq: int
    ) -> Checkpoint | None:
        """Load and migrate Checkpoint at exact (task_id, step_seq), or return None."""
        row = await self._with_repo(lambda r: r.load_by_seq(str(task_id), step_seq))
        return _row_to_checkpoint(row) if row is not None else None

    async def restore_state(
        self,
        task_id: TaskId | str,
        *,
        step_seq: int | None = None,
        task: Task | None = None,
        budget: TaskBudget | None = None,
        mode: TaskMode | None = None,
    ) -> AgentRuntimeState | None:
        """Load latest or targeted checkpoint and hydrate AgentRuntimeState."""
        ckpt = (
            await self.load_by_seq(task_id, step_seq)
            if step_seq is not None
            else await self.load_latest(task_id)
        )
        if ckpt is None:
            return None
        return AgentRuntimeState.from_snapshot(
            ckpt.state, task=task, budget=budget, mode=mode
        )

    async def prune(self, task_id: TaskId | str, *, keep_last: int = 5) -> int:
        """Prune older checkpoints for task_id and return number removed."""
        deleted: int = await self._with_repo(
            lambda r: r.prune(str(task_id), keep_last=keep_last)
        )
        return deleted


__all__ = [
    "CheckpointRepoPort",
    "CheckpointUowPort",
    "Checkpointer",
    "InMemoryCheckpointRepo",
]
