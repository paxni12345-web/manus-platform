"""Grader enforcing task Cost Guard dollar, step, and wall-clock thresholds.

Callers: evals/runner.py and unit tests.
Constraints: Pure arithmetic comparison against EvalTargetContext; zero network.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from evals.grader_base import EvalTargetContext, GradeResult


class CostCheckGrader:
    """Verifies task execution stayed within `max_usd` and optional step/time caps."""

    grader_type = "cost_check"

    async def grade(
        self, ctx: EvalTargetContext, params: Mapping[str, Any]
    ) -> GradeResult:
        """Compare spent_usd, steps, and elapsed_seconds against configured caps."""
        max_usd = float(params.get("max_usd", ctx.max_cost_usd))
        max_steps = params.get("max_steps")
        max_seconds = params.get("max_seconds")

        failures: list[str] = []
        if max_usd < 0:
            failures.append(f"invalid max_usd={max_usd}")
        elif ctx.spent_usd > max_usd + 1e-9:
            failures.append(f"spent_usd ${ctx.spent_usd:.4f} > max_usd ${max_usd:.4f}")

        if max_steps is not None and ctx.steps > int(max_steps):
            failures.append(f"steps {ctx.steps} > max_steps {int(max_steps)}")
        if max_seconds is not None and ctx.elapsed_seconds > float(max_seconds):
            lim = float(max_seconds)
            failures.append(f"elapsed {ctx.elapsed_seconds:.1f}s > {lim:.1f}s")

        passed = not failures
        score = 1.0 if passed else 0.0
        notes = (
            f"cost ${ctx.spent_usd:.4f} <= ${max_usd:.4f}"
            if passed
            else "; ".join(failures)
        )
        return GradeResult(
            grader_type=self.grader_type,
            passed=passed,
            score=score,
            notes=notes,
            details={
                "spent_usd": ctx.spent_usd,
                "max_usd": max_usd,
                "steps": ctx.steps,
                "elapsed_seconds": ctx.elapsed_seconds,
            },
        )
