"""Bounded observe->decide->act->verify GUI agent execution loop."""

from __future__ import annotations

import time
from collections.abc import Callable
from enum import StrEnum
from typing import Protocol

from pydantic import BaseModel, ConfigDict

from packages.contracts.gui import (
    GuiActionKind,
    GuiActionSpec,
    GuiTakeoverTrigger,
)
from packages.gui_agent.env.base import GuiEnvironment
from packages.gui_agent.planner.stuck_detector import StuckDetector
from packages.gui_agent.planner.verifier import ActionVerifier
from packages.gui_agent.safety.sensitive_screen import (
    SensitiveScreenDetector,
    TakeoverRequested,
)


class LoopStopReason(StrEnum):
    """Reason the GUI observe-decide-act-verify loop terminated."""

    done = "done"
    budget_exhausted = "budget_exhausted"
    stuck = "stuck"
    takeover_required = "takeover_required"
    error = "error"


class LoopBudget(BaseModel):
    """Step, token, and wall-clock limits for a GUI loop run."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    max_steps: int = 25
    max_tokens: int = 50_000
    max_seconds: float = 180.0


class GuiLoopResult(BaseModel):
    """Final summary of a GUI loop execution."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    stop_reason: LoopStopReason
    steps_executed: int
    tokens_used: int
    elapsed_seconds: float
    takeover_trigger: GuiTakeoverTrigger | None = None
    message: str = ""


class LoopStepPlannerPort(Protocol):
    """Protocol for the step planner used by GuiLoop."""

    async def plan_next_step(
        self,
        *,
        goal: str,
        subgoal: str,
        current_ocr: str,
        current_screenshot_ref: str | None = None,
    ) -> GuiActionSpec:
        """Choose the next GUI action."""

    def record_outcome(
        self,
        step_index: int,
        action: GuiActionSpec,
        *,
        ok: bool,
        summary: str,
    ) -> None:
        """Record the outcome of the executed step."""


class GuiLoop:
    """Executes the bounded observe -> decide -> act -> verify loop."""

    def __init__(
        self,
        *,
        env: GuiEnvironment,
        step_planner: LoopStepPlannerPort,
        ocr_reader: Callable[[bytes], str] | None = None,
        sensitive_detector: SensitiveScreenDetector | None = None,
        stuck_detector: StuckDetector | None = None,
        verifier: ActionVerifier | None = None,
    ) -> None:
        self._env = env
        self._step_planner = step_planner
        self._ocr_reader = ocr_reader or (lambda _b: "")
        self._sensitive = sensitive_detector or SensitiveScreenDetector()
        self._stuck = stuck_detector or StuckDetector()
        self._verifier = verifier or ActionVerifier()

    async def run(
        self,
        *,
        goal: str,
        budget: LoopBudget | None = None,
        tokens_per_step: int = 500,
    ) -> GuiLoopResult:
        """Run the GUI loop until done, stuck, takeover, or budget exhausted."""
        limits = budget or LoopBudget()
        started = time.monotonic()
        steps = 0
        tokens = 0

        while True:
            elapsed = time.monotonic() - started
            if (
                steps >= limits.max_steps
                or tokens >= limits.max_tokens
                or elapsed >= limits.max_seconds
            ):
                return GuiLoopResult(
                    stop_reason=LoopStopReason.budget_exhausted,
                    steps_executed=steps,
                    tokens_used=tokens,
                    elapsed_seconds=elapsed,
                    message="GUI loop budget exhausted",
                )

            before_shot = await self._env.screenshot()
            ocr_text = self._ocr_reader(before_shot.image_bytes)

            try:
                self._sensitive.assert_safe(ocr_text)
            except TakeoverRequested as exc:
                return GuiLoopResult(
                    stop_reason=LoopStopReason.takeover_required,
                    steps_executed=steps,
                    tokens_used=tokens,
                    elapsed_seconds=time.monotonic() - started,
                    takeover_trigger=exc.trigger,
                    message=exc.reason,
                )

            action = await self._step_planner.plan_next_step(
                goal=goal,
                subgoal=goal,
                current_ocr=ocr_text,
                current_screenshot_ref=before_shot.hash_digest,
            )
            tokens += tokens_per_step

            if action.kind == GuiActionKind.done:
                return GuiLoopResult(
                    stop_reason=LoopStopReason.done,
                    steps_executed=steps,
                    tokens_used=tokens,
                    elapsed_seconds=time.monotonic() - started,
                    message="Agent declared goal complete",
                )

            outcome = await self._env.act(action)
            steps += 1
            after_shot = await self._env.screenshot()
            verify_res = self._verifier.verify(
                before_hash=before_shot.hash_digest,
                after_hash=after_shot.hash_digest,
                outcome=outcome,
                after_ocr=self._ocr_reader(after_shot.image_bytes),
            )
            self._step_planner.record_outcome(
                steps - 1,
                action,
                ok=outcome.ok,
                summary=verify_res.reason,
            )

            stuck = self._stuck.record(after_shot.hash_digest, action)
            if stuck.stuck:
                msg = f"Stuck ({stuck.reason.value}): {stuck.recommended_strategy}"
                return GuiLoopResult(
                    stop_reason=LoopStopReason.stuck,
                    steps_executed=steps,
                    tokens_used=tokens,
                    elapsed_seconds=time.monotonic() - started,
                    message=msg,
                )
