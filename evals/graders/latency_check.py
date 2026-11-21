"""Grader enforcing end-to-end and time-to-first-token latency thresholds.

Callers: evals/runner.py and unit tests.
Constraints: Pure Python + stdlib; <100 LOC; zero network calls.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from evals.grader_base import EvalTargetContext, GradeResult


class LatencyCheckGrader:
    """Checks `ctx.elapsed_seconds` and optional `ttft_seconds` against thresholds."""

    grader_type = "latency_check"

    async def grade(
        self, ctx: EvalTargetContext, params: Mapping[str, Any]
    ) -> GradeResult:
        """Fail if total elapsed time or TTFT exceeds configured limits."""
        failures: list[str] = []
        max_seconds = params.get("max_seconds")
        if max_seconds is not None:
            limit = float(max_seconds)
            if ctx.elapsed_seconds > limit:
                failures.append(f"elapsed {ctx.elapsed_seconds:.3f}s > {limit:.3f}s")

        max_ttft = params.get("max_ttft_seconds")
        ttft = ctx.extra.get("ttft_seconds")
        if max_ttft is not None and ttft is not None:
            t_limit = float(max_ttft)
            t_val = float(ttft)
            if t_val > t_limit:
                failures.append(f"ttft {t_val:.3f}s > {t_limit:.3f}s")

        passed = not failures
        return GradeResult(
            grader_type=self.grader_type,
            passed=passed,
            score=1.0 if passed else 0.0,
            notes="latency within budget" if passed else "; ".join(failures),
            details={
                "elapsed_seconds": ctx.elapsed_seconds,
                "ttft_seconds": ttft,
            },
        )
