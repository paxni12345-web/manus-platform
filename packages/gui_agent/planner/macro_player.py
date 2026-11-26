"""Macro player with periodic screen checks and model fallback on UI drift."""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping

from pydantic import BaseModel, ConfigDict

from packages.contracts.gui import GuiActionOutcome, GuiActionSpec
from packages.gui_agent.planner.macro_recorder import GuiMacro


class MacroPlaybackResult(BaseModel):
    """Outcome of replaying a recorded GUI macro."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    completed: bool
    executed_steps: int
    fallback_to_model: bool
    reason: str


class MacroPlayer:
    """Replays GuiMacro steps with UI-shift tolerance and model fallback."""

    async def play(
        self,
        macro: GuiMacro,
        *,
        execute: Callable[[GuiActionSpec], Awaitable[GuiActionOutcome]],
        read_ocr: Callable[[], Awaitable[str]],
        variables: Mapping[str, str] = (),  # type: ignore[assignment]
        tolerance_matcher: Callable[[str, str], bool] | None = None,
    ) -> MacroPlaybackResult:
        """Execute macro steps with variable substitution and periodic OCR checks."""
        vars_map = dict(variables)
        executed = 0

        for step in macro.steps:
            if step.expected_ocr:
                current_ocr = await read_ocr()
                matched = (
                    tolerance_matcher(step.expected_ocr, current_ocr)
                    if tolerance_matcher is not None
                    else self._default_tolerant_match(step.expected_ocr, current_ocr)
                )
                if not matched:
                    return MacroPlaybackResult(
                        completed=False,
                        executed_steps=executed,
                        fallback_to_model=True,
                        reason=f"Screen drifted from expected '{step.expected_ocr}'",
                    )

            action = step.action
            if step.variable_key is not None:
                if step.variable_key not in vars_map:
                    return MacroPlaybackResult(
                        completed=False,
                        executed_steps=executed,
                        fallback_to_model=True,
                        reason=f"Missing macro variable '{step.variable_key}'",
                    )
                action = action.model_copy(update={"text": vars_map[step.variable_key]})

            outcome = await execute(action)
            if not outcome.ok:
                return MacroPlaybackResult(
                    completed=False,
                    executed_steps=executed,
                    fallback_to_model=True,
                    reason=outcome.error or "Macro step execution failed",
                )
            executed += 1

        return MacroPlaybackResult(
            completed=True,
            executed_steps=executed,
            fallback_to_model=False,
            reason="Macro completed successfully",
        )

    @staticmethod
    def _default_tolerant_match(expected: str, actual_ocr: str) -> bool:
        """Tolerate minor label/whitespace shifts by matching normalized keywords."""
        tokens = [tok for tok in expected.lower().split() if len(tok) >= 3]
        if not tokens:
            return True
        actual_lower = actual_ocr.lower()
        hits = sum(1 for tok in tokens if tok in actual_lower)
        return hits >= max(1, (len(tokens) + 1) // 2)
