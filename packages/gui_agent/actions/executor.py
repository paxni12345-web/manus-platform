"""Action executor with bounded timeout and post-action observation."""

from __future__ import annotations

import asyncio
from typing import Protocol, runtime_checkable

from packages.gui_agent.perception.diff import compute_screen_diff
from packages.gui_agent.types import Action, ActionResult, Observation


@runtime_checkable
class ActionBackend(Protocol):
    """Protocol for dispatching actions to a sandboxed GUI runtime."""

    async def dispatch(self, action: Action) -> None:
        """Execute `action` inside the target environment."""

    async def observe(self) -> Observation:
        """Capture a fresh `Observation` from the target environment."""


class ActionExecutor:
    """Executes GUI actions with timeout protection and diff verification."""

    def __init__(self, timeout_seconds: float = 10.0) -> None:
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        self.timeout_seconds = timeout_seconds

    async def execute(
        self,
        backend: ActionBackend,
        action: Action,
        pre_observation: Observation | None = None,
    ) -> ActionResult:
        """Run `action` with timeout and return `ActionResult` with post-obs."""
        try:
            await asyncio.wait_for(
                backend.dispatch(action), timeout=self.timeout_seconds
            )
            post_obs = await asyncio.wait_for(
                backend.observe(), timeout=self.timeout_seconds
            )
        except TimeoutError:
            return ActionResult(
                ok=False,
                error=f"Action {action.kind.value} timed out after "
                f"{self.timeout_seconds}s",
                screen_changed=False,
            )
        except Exception as exc:  # noqa: BLE001
            return ActionResult(
                ok=False,
                error=str(exc)[:512] or type(exc).__name__,
                screen_changed=False,
            )

        changed = True
        if pre_observation is not None:
            diff = compute_screen_diff(pre_observation.screenshot, post_obs.screenshot)
            changed = diff.changed

        return ActionResult(
            ok=True,
            post_observation=post_obs,
            screen_changed=changed,
        )


__all__ = ["ActionBackend", "ActionExecutor"]
