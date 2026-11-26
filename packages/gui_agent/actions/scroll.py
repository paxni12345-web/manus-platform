"""Directional scroll controller with end-of-page detection."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from packages.gui_agent.actions.executor import ActionBackend, ActionExecutor
from packages.gui_agent.types import Action, ActionKind, Observation

_VALID_DIRECTIONS = frozenset({"up", "down", "left", "right"})


class ScrollOutcome(BaseModel):
    """Result of scrolling until target steps complete or page end is reached."""

    model_config = ConfigDict(extra="forbid")

    steps_executed: int
    reached_end: bool
    last_observation: Observation | None = None


class ScrollController:
    """Executes bounded directional scrolls and stops when screen stops changing."""

    async def scroll_until_end(
        self,
        executor: ActionExecutor,
        backend: ActionBackend,
        direction: str = "down",
        amount: int = 300,
        max_steps: int = 5,
        initial_observation: Observation | None = None,
    ) -> ScrollOutcome:
        """Scroll repeatedly in `direction`, stopping if the screen stops changing."""
        if direction not in _VALID_DIRECTIONS:
            raise ValueError(f"Invalid scroll direction: {direction!r}")
        prev_obs = initial_observation or await backend.observe()
        steps = 0
        for _ in range(max_steps):
            action = Action(kind=ActionKind.scroll, direction=direction, amount=amount)
            res = await executor.execute(backend, action, pre_observation=prev_obs)
            steps += 1
            if not res.ok:
                return ScrollOutcome(
                    steps_executed=steps,
                    reached_end=False,
                    last_observation=res.post_observation,
                )
            if not res.screen_changed:
                return ScrollOutcome(
                    steps_executed=steps,
                    reached_end=True,
                    last_observation=res.post_observation,
                )
            if res.post_observation is not None:
                prev_obs = res.post_observation
        return ScrollOutcome(
            steps_executed=steps, reached_end=False, last_observation=prev_obs
        )


__all__ = ["ScrollController", "ScrollOutcome"]
