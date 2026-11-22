"""Pre-finish self-check loop: evaluate output against rubric, revise up to 2x.

Callers: agent_core/finish_validator.py, agent_core/loop.py.
Constraints: Maximum 2 revision rounds before returning final outcome.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Final

from packages.agent_core.quality.rubrics import QualityRubric, get_rubric

MAX_SELF_CHECK_REVISIONS: Final[int] = 2


@dataclass(frozen=True, slots=True)
class JudgeVerdict:
    """Result returned by a rubric judge."""

    passed: bool
    feedback: str = ""
    missing_items: tuple[str, ...] = ()


JudgeFn = Callable[[str, QualityRubric], Awaitable[JudgeVerdict]]
ReviseFn = Callable[[str, JudgeVerdict], Awaitable[str]]


@dataclass(slots=True)
class SelfCheckOutcome:
    """Final outcome after running up to max_revisions self-check rounds."""

    passed: bool
    final_output: str
    revisions_used: int = 0
    feedback_history: list[str] = field(default_factory=list)


class SelfChecker:
    """Evaluate output against a mode rubric and trigger up to 2 revision rounds."""

    def __init__(self, *, max_revisions: int = MAX_SELF_CHECK_REVISIONS) -> None:
        self._max_revisions = max(0, min(max_revisions, MAX_SELF_CHECK_REVISIONS))

    async def run(
        self,
        initial_output: str,
        *,
        mode_or_kind: str = "fast",
        judge: JudgeFn,
        revise: ReviseFn,
    ) -> SelfCheckOutcome:
        """Judge initial_output and revise up to max_revisions times if failing."""
        rubric = get_rubric(mode_or_kind)
        current = initial_output
        history: list[str] = []

        for round_idx in range(self._max_revisions + 1):
            verdict = await judge(current, rubric)
            if verdict.passed:
                return SelfCheckOutcome(
                    passed=True,
                    final_output=current,
                    revisions_used=round_idx,
                    feedback_history=history,
                )
            history.append(verdict.feedback)
            if round_idx == self._max_revisions:
                break
            current = await revise(current, verdict)

        return SelfCheckOutcome(
            passed=False,
            final_output=current,
            revisions_used=self._max_revisions,
            feedback_history=history,
        )
