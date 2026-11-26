"""Unit tests for `packages.gui_agent.actions.mouse`."""

from __future__ import annotations

from packages.gui_agent.actions.executor import ActionExecutor
from packages.gui_agent.actions.mouse import MouseController
from packages.gui_agent.types import Action, ActionKind, Observation


class _RecordingBackend:
    def __init__(self) -> None:
        self.dispatched: list[Action] = []

    async def dispatch(self, action: Action) -> None:
        self.dispatched.append(action)

    async def observe(self) -> Observation:
        return Observation(screenshot=b"canvas-updated")


async def test_mouse_drag_executes_on_canvas() -> None:
    backend = _RecordingBackend()
    executor = ActionExecutor()
    mouse = MouseController(step_delay_ms=10)

    res = await mouse.execute_drag(executor, backend, 10, 20, 200, 300)
    assert res.ok is True
    assert backend.dispatched[0].kind == ActionKind.drag
    assert (backend.dispatched[0].x, backend.dispatched[0].y) == (10, 20)
    assert (backend.dispatched[0].to_x, backend.dispatched[0].to_y) == (200, 300)
