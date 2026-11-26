"""Integration test: GUI worker crash mid-loop and checkpointed resume."""

from __future__ import annotations

import pytest

from apps.worker.gui_worker import GuiWorker, InMemoryGuiCheckpointStore
from packages.contracts.gui import (
    GuiActionKind,
    GuiActionOutcome,
    GuiActionSpec,
    GuiSessionState,
)


class _CrashableGuiExecutor:
    """Simulated GUI executor that crashes once at a configured step index."""

    def __init__(self, crash_on_call_index: int | None = None) -> None:
        self._crash_on = crash_on_call_index
        self.calls: list[tuple[str, GuiActionSpec]] = []

    async def execute_gui_action(
        self, session_id: str, action: GuiActionSpec
    ) -> GuiActionOutcome:
        call_idx = len(self.calls)
        if self._crash_on is not None and call_idx == self._crash_on:
            raise RuntimeError("Simulated worker crash mid-loop")
        self.calls.append((session_id, action))
        return GuiActionOutcome(
            ok=True,
            screen_changed=True,
            screenshot_ref=f"s3://masked/{session_id}/step_{call_idx}.png",
        )

    async def find_element(self, session_id: str, description: str) -> str | None:
        _ = (session_id, description)
        return None

    async def read_screen(self, session_id: str) -> str:
        _ = session_id
        return ""


@pytest.mark.integration
@pytest.mark.asyncio
async def test_gui_worker_resumes_from_checkpoint_without_duplicate_steps() -> None:
    store = InMemoryGuiCheckpointStore()
    actions = [
        GuiActionSpec(kind=GuiActionKind.open_app, target_ref="browser"),
        GuiActionSpec(kind=GuiActionKind.click, x=100, y=200),
        GuiActionSpec(kind=GuiActionKind.type, text="hello"),
        GuiActionSpec(kind=GuiActionKind.done),
    ]

    crashing_exec = _CrashableGuiExecutor(crash_on_call_index=2)
    worker_1 = GuiWorker(executor=crashing_exec, checkpoints=store)
    with pytest.raises(RuntimeError, match="Simulated worker crash"):
        await worker_1.run_session("gui-sess-1", actions)

    assert len(crashing_exec.calls) == 2
    ckpt = await store.load("gui-sess-1")
    assert ckpt is not None
    assert ckpt.next_step_index == 2
    assert ckpt.state == GuiSessionState.running
    assert len(store.steps["gui-sess-1"]) == 2

    # New worker resumes from checkpoint index 2
    healthy_exec = _CrashableGuiExecutor()
    worker_2 = GuiWorker(executor=healthy_exec, checkpoints=store)
    result = await worker_2.run_session("gui-sess-1", actions)

    assert result.state == GuiSessionState.completed
    assert result.executed_indices == (2, 3)
    assert result.next_step_index == 4
    assert len(healthy_exec.calls) == 2
    assert [s.step_index for s in store.steps["gui-sess-1"]] == [0, 1, 2, 3]
