"""Dedicated GUI agent worker loop with crash-resilient checkpoint resume.

Callers: apps.worker.main and tests.unit.worker.test_gui_worker.
Constraints: Uses GuiToolExecutorPort from packages.contracts.gui only.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Protocol

from packages.contracts.gui import (
    GuiActionKind,
    GuiActionSpec,
    GuiSessionState,
    GuiStepRecord,
    GuiTakeoverTrigger,
    GuiToolExecutorPort,
)


@dataclass(frozen=True, slots=True)
class GuiWorkerCheckpoint:
    """Persisted progress checkpoint for crash-resilient GUI loop resume."""

    session_id: str
    next_step_index: int = 0
    state: GuiSessionState = GuiSessionState.running
    takeover_reason: GuiTakeoverTrigger | None = None


class GuiCheckpointStore(Protocol):
    """Port for loading and saving GUI worker checkpoints and step records."""

    async def load(self, session_id: str) -> GuiWorkerCheckpoint | None:
        """Return latest checkpoint for `session_id`, or None if starting fresh."""

    async def save(
        self, checkpoint: GuiWorkerCheckpoint, step: GuiStepRecord | None = None
    ) -> None:
        """Persist `checkpoint` and optional newly completed `step`."""


@dataclass
class InMemoryGuiCheckpointStore:
    """In-memory checkpoint store for unit tests and local worker runs."""

    checkpoints: dict[str, GuiWorkerCheckpoint] = field(default_factory=dict)
    steps: dict[str, list[GuiStepRecord]] = field(default_factory=dict)

    async def load(self, session_id: str) -> GuiWorkerCheckpoint | None:
        """Load latest checkpoint for `session_id`."""
        return self.checkpoints.get(session_id)

    async def save(
        self, checkpoint: GuiWorkerCheckpoint, step: GuiStepRecord | None = None
    ) -> None:
        """Save `checkpoint` and append `step` if not already recorded."""
        self.checkpoints[checkpoint.session_id] = checkpoint
        if step is not None:
            bucket = self.steps.setdefault(checkpoint.session_id, [])
            if all(existing.step_index != step.step_index for existing in bucket):
                bucket.append(step)


@dataclass(frozen=True, slots=True)
class GuiWorkerRunResult:
    """Summary of a GUI worker execution or resumed run."""

    session_id: str
    state: GuiSessionState
    executed_indices: tuple[int, ...]
    next_step_index: int
    takeover_reason: GuiTakeoverTrigger | None = None


class GuiWorker:
    """Executes GUI action plans with checkpointing to prevent duplicate steps."""

    def __init__(
        self,
        executor: GuiToolExecutorPort,
        checkpoints: GuiCheckpointStore,
    ) -> None:
        self._executor = executor
        self._checkpoints = checkpoints

    async def run_session(
        self,
        session_id: str,
        actions: Sequence[GuiActionSpec],
    ) -> GuiWorkerRunResult:
        """Run or resume `actions` from the last persisted checkpoint."""
        ckpt = await self._checkpoints.load(session_id)
        start_idx = ckpt.next_step_index if ckpt is not None else 0
        executed: list[int] = []

        if start_idx >= len(actions):
            final_state = ckpt.state if ckpt is not None else GuiSessionState.completed
            return GuiWorkerRunResult(
                session_id=session_id,
                state=final_state,
                executed_indices=(),
                next_step_index=start_idx,
                takeover_reason=ckpt.takeover_reason if ckpt else None,
            )

        for idx in range(start_idx, len(actions)):
            action = actions[idx]
            outcome = await self._executor.execute_gui_action(session_id, action)
            executed.append(idx)

            step = GuiStepRecord(
                session_id=session_id,
                step_index=idx,
                action=action,
                ok=outcome.ok,
                masked_screenshot_key=outcome.screenshot_ref,
            )

            if outcome.takeover_required is not None:
                paused = GuiWorkerCheckpoint(
                    session_id=session_id,
                    next_step_index=idx + 1,
                    state=GuiSessionState.takeover_active,
                    takeover_reason=outcome.takeover_required,
                )
                await self._checkpoints.save(paused, step)
                return GuiWorkerRunResult(
                    session_id=session_id,
                    state=GuiSessionState.takeover_active,
                    executed_indices=tuple(executed),
                    next_step_index=idx + 1,
                    takeover_reason=outcome.takeover_required,
                )

            if not outcome.ok:
                failed = GuiWorkerCheckpoint(
                    session_id=session_id,
                    next_step_index=idx + 1,
                    state=GuiSessionState.failed,
                )
                await self._checkpoints.save(failed, step)
                return GuiWorkerRunResult(
                    session_id=session_id,
                    state=GuiSessionState.failed,
                    executed_indices=tuple(executed),
                    next_step_index=idx + 1,
                )

            is_done = action.kind == GuiActionKind.done or idx == len(actions) - 1
            next_state = (
                GuiSessionState.completed if is_done else GuiSessionState.running
            )
            await self._checkpoints.save(
                GuiWorkerCheckpoint(
                    session_id=session_id,
                    next_step_index=idx + 1,
                    state=next_state,
                ),
                step,
            )
            if is_done:
                break

        final_ckpt = await self._checkpoints.load(session_id)
        return GuiWorkerRunResult(
            session_id=session_id,
            state=final_ckpt.state if final_ckpt else GuiSessionState.completed,
            executed_indices=tuple(executed),
            next_step_index=final_ckpt.next_step_index if final_ckpt else len(actions),
        )


__all__ = [
    "GuiCheckpointStore",
    "GuiWorker",
    "GuiWorkerCheckpoint",
    "GuiWorkerRunResult",
    "InMemoryGuiCheckpointStore",
]
