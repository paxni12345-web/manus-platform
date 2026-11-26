"""Bounded-context step planner keeping only the latest screenshot and short history."""

from __future__ import annotations

from collections import deque
from typing import Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict

from packages.contracts.gui import GuiActionKind, GuiActionSpec


class StepHistoryItem(BaseModel):
    """Compact text summary of a past step (never holds raw screenshot bytes)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    step_index: int
    action_kind: GuiActionKind
    outcome_ok: bool
    summary: str


class StepContext(BaseModel):
    """Bounded prompt context passed to the GUI step decision model."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    goal: str
    subgoal: str
    current_ocr: str
    current_screenshot_ref: str | None = None
    history: tuple[StepHistoryItem, ...] = ()


@runtime_checkable
class StepPlannerPort(Protocol):
    """Model/heuristic port that chooses the next GuiActionSpec from StepContext."""

    async def decide_next(self, context: StepContext) -> GuiActionSpec:
        """Select the next action given bounded context."""


class StepPlanner:
    """Maintains a fixed-size history window so context never grows with step count."""

    def __init__(
        self,
        port: StepPlannerPort,
        *,
        max_history: int = 5,
        max_ocr_chars: int = 2048,
    ) -> None:
        self._port = port
        self._max_history = max_history
        self._max_ocr_chars = max_ocr_chars
        self._history: deque[StepHistoryItem] = deque(maxlen=max_history)

    def record_outcome(
        self,
        step_index: int,
        action: GuiActionSpec,
        *,
        ok: bool,
        summary: str,
    ) -> None:
        """Append a compact text summary of a completed step."""
        self._history.append(
            StepHistoryItem(
                step_index=step_index,
                action_kind=action.kind,
                outcome_ok=ok,
                summary=summary[:256],
            )
        )

    def build_context(
        self,
        *,
        goal: str,
        subgoal: str,
        current_ocr: str,
        current_screenshot_ref: str | None = None,
    ) -> StepContext:
        """Construct a bounded StepContext containing only the latest screenshot ref."""
        return StepContext(
            goal=goal,
            subgoal=subgoal,
            current_ocr=current_ocr[: self._max_ocr_chars],
            current_screenshot_ref=current_screenshot_ref,
            history=tuple(self._history),
        )

    async def plan_next_step(
        self,
        *,
        goal: str,
        subgoal: str,
        current_ocr: str,
        current_screenshot_ref: str | None = None,
    ) -> GuiActionSpec:
        """Build bounded context and ask StepPlannerPort for the next action."""
        ctx = self.build_context(
            goal=goal,
            subgoal=subgoal,
            current_ocr=current_ocr,
            current_screenshot_ref=current_screenshot_ref,
        )
        return await self._port.decide_next(ctx)
