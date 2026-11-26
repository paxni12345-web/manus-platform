"""Mouse action builders and paced execution helpers."""

from __future__ import annotations

from packages.gui_agent.actions.executor import ActionBackend, ActionExecutor
from packages.gui_agent.types import Action, ActionKind, ActionResult


class MouseController:
    """Builds and executes click, double-click, right-click, drag, and hover."""

    def __init__(self, step_delay_ms: int = 50) -> None:
        self.step_delay_ms = max(0, step_delay_ms)

    def click(self, x: int, y: int) -> Action:
        """Build a left-click action at `(x, y)`."""
        return Action(kind=ActionKind.click, x=x, y=y)

    def double_click(self, x: int, y: int) -> Action:
        """Build a double-click action at `(x, y)`."""
        return Action(kind=ActionKind.double_click, x=x, y=y)

    def right_click(self, x: int, y: int) -> Action:
        """Build a right-click action at `(x, y)`."""
        return Action(kind=ActionKind.right_click, x=x, y=y)

    def drag(
        self,
        from_x: int,
        from_y: int,
        to_x: int,
        to_y: int,
    ) -> list[Action]:
        """Build a paced drag sequence from `(from_x, from_y)` to `(to_x, to_y)`."""
        actions = [
            Action(
                kind=ActionKind.drag,
                x=from_x,
                y=from_y,
                to_x=to_x,
                to_y=to_y,
            )
        ]
        if self.step_delay_ms > 0:
            actions.append(Action(kind=ActionKind.wait, amount=self.step_delay_ms))
        return actions

    async def execute_drag(
        self,
        executor: ActionExecutor,
        backend: ActionBackend,
        from_x: int,
        from_y: int,
        to_x: int,
        to_y: int,
    ) -> ActionResult:
        """Execute a drag sequence and return the final `ActionResult`."""
        last = ActionResult(ok=True)
        for act in self.drag(from_x, from_y, to_x, to_y):
            last = await executor.execute(backend, act)
            if not last.ok:
                return last
        return last


__all__ = ["MouseController"]
