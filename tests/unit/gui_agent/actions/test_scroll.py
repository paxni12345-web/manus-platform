"""Unit tests for `packages.gui_agent.actions.scroll`."""

from __future__ import annotations

from packages.gui_agent.actions.executor import ActionExecutor
from packages.gui_agent.actions.scroll import ScrollController
from packages.gui_agent.types import Action, Observation


class _ScrollBackend:
    def __init__(self) -> None:
        self.calls = 0

    async def dispatch(self, action: Action) -> None:
        self.calls += 1

    async def observe(self) -> Observation:
        # Changes for first two scrolls, then hits bottom (same frame).
        frame = b"frame-1" if self.calls == 1 else b"frame-bottom"
        return Observation(screenshot=frame)


async def test_scroll_stops_when_reaching_end_of_page() -> None:
    backend = _ScrollBackend()
    outcome = await ScrollController().scroll_until_end(
        ActionExecutor(),
        backend,
        direction="down",
        max_steps=5,
        initial_observation=Observation(screenshot=b"frame-0"),
    )
    assert outcome.reached_end is True
    assert outcome.steps_executed == 3
