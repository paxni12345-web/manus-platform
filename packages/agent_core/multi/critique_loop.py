"""Bounded worker-reviewer critique loop."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class CritiqueFeedback:
    """Reviewer verdict and actionable feedback for a single round."""

    approved: bool
    feedback: str


@dataclass(frozen=True, slots=True)
class CritiqueLoopResult:
    """Final outcome of a bounded critique loop."""

    approved: bool
    rounds_used: int
    final_output: str
    history: list[CritiqueFeedback] = field(default_factory=list)


class CritiqueLoop:
    """Runs worker generation and reviewer critique up to max_rounds."""

    def __init__(self, *, max_rounds: int = 3) -> None:
        if max_rounds < 1:
            raise ValueError("max_rounds must be >= 1.")
        self.max_rounds = max_rounds

    async def run(
        self,
        *,
        worker: Callable[[int, str | None], Awaitable[str]],
        reviewer: Callable[[int, str], Awaitable[CritiqueFeedback]],
    ) -> CritiqueLoopResult:
        """Execute up to max_rounds of worker -> reviewer iteration."""
        history: list[CritiqueFeedback] = []
        last_feedback: str | None = None
        output = ""

        for round_idx in range(1, self.max_rounds + 1):
            output = await worker(round_idx, last_feedback)
            verdict = await reviewer(round_idx, output)
            history.append(verdict)
            if verdict.approved:
                return CritiqueLoopResult(
                    approved=True,
                    rounds_used=round_idx,
                    final_output=output,
                    history=history,
                )
            last_feedback = verdict.feedback

        return CritiqueLoopResult(
            approved=False,
            rounds_used=self.max_rounds,
            final_output=output,
            history=history,
        )


__all__ = ["CritiqueFeedback", "CritiqueLoop", "CritiqueLoopResult"]
