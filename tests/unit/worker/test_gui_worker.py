"""Unit tests for GuiWorker crash-resilient checkpoint resume."""

from __future__ import annotations

import pytest

from apps.worker.gui_worker import GuiWorker, InMemoryGuiCheckpointStore
from packages.contracts.gui import (
    GuiActionKind,
    GuiActionOutcome,
    GuiActionSpec,
    GuiSessionState,
)


class _CrashingExecutor:
    def __init__(self, crash_on_index: int | None = None) -> None:
        self.calls: list[tuple[str, GuiActionKind]] = []
        self._crash_on = crash_on_index
        self._counter = 0

    async def execute_gui_action(
        self, session_id: str, action: GuiActionSpec
    ) -> GuiActionOutcome:
        if self._crash_on is not None and self._counter == self._crash_on:
            self._crash_on = None
            raise RuntimeError("Worker process crashed")
        self._counter += 1
        self.calls.append((session_id, action.kind))
        return GuiActionOutcome(
            ok=True, screenshot_ref=f"s3://masked/{self._counter}.png"
        )

    async def find_element(self, session_id: str, description: str) -> str | None:
        return None

    async def read_screen(self, session_id: str) -> str:
        return ""


@pytest.mark.asyncio
async def test_gui_worker_resumes_from_checkpoint_without_duplicates() -> None:
    """Resume from checkpoint after crash without duplicate step execution."""
    store = InMemoryGuiCheckpointStore()
    actions = [
        GuiActionSpec(kind=GuiActionKind.open_app, text="browser"),
        GuiActionSpec(kind=GuiActionKind.click, x=120, y=240),
        GuiActionSpec(kind=GuiActionKind.done),
    ]

    crashing_exec = _CrashingExecutor(crash_on_index=1)
    worker1 = GuiWorker(crashing_exec, store)

    with pytest.raises(RuntimeError, match="Worker process crashed"):
        await worker1.run_session("gui-sess-1", actions)

    # Step 0 was saved in checkpoint before crash on step 1
    assert len(crashing_exec.calls) == 1
    ckpt = await store.load("gui-sess-1")
    assert ckpt is not None
    assert ckpt.next_step_index == 1

    # New worker instance resumes from step 1 and never duplicates step 0
    resumed_exec = _CrashingExecutor()
    worker2 = GuiWorker(resumed_exec, store)
    result = await worker2.run_session("gui-sess-1", actions)

    assert result.state == GuiSessionState.completed
    assert result.executed_indices == (1, 2)
    assert [kind for _sid, kind in resumed_exec.calls] == [
        GuiActionKind.click,
        GuiActionKind.done,
    ]
    recorded = store.steps["gui-sess-1"]
    assert [s.step_index for s in recorded] == [0, 1, 2]
