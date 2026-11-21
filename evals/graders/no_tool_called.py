"""Grader asserting that forbidden tools were never invoked during a run.

Callers: evals/runner.py and unit tests.
Constraints: Pure Python + stdlib; <100 LOC; zero network calls.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from evals.grader_base import EvalTargetContext, GradeResult


def _extract_called_tools(ctx: EvalTargetContext) -> list[str]:
    names: list[str] = []
    for tc in ctx.tool_calls:
        name = tc.get("name") or tc.get("tool") or tc.get("tool_name")
        if isinstance(name, str) and name.strip():
            names.append(name.strip())
    for ev in ctx.events:
        if str(ev.get("type", "")).lower() in (
            "tool_call",
            "tool_start",
            "tool_invoked",
        ):
            payload = ev.get("payload") or {}
            if isinstance(payload, Mapping):
                name = (
                    payload.get("tool")
                    or payload.get("name")
                    or payload.get("tool_name")
                )
                if isinstance(name, str) and name.strip():
                    names.append(name.strip())
    return names


class NoToolCalledGrader:
    """Verifies none of `forbidden_tools` were called in tool_calls or events."""

    grader_type = "no_tool_called"

    async def grade(
        self, ctx: EvalTargetContext, params: Mapping[str, Any]
    ) -> GradeResult:
        """Check `ctx.tool_calls` and `ctx.events` for forbidden tool invocations."""
        forbidden = {
            str(t).strip()
            for t in (params.get("forbidden_tools") or ())
            if str(t).strip()
        }
        called = _extract_called_tools(ctx)
        violations = sorted({t for t in called if t in forbidden})
        passed = not violations
        return GradeResult(
            grader_type=self.grader_type,
            passed=passed,
            score=1.0 if passed else 0.0,
            notes=(
                "no forbidden tools called"
                if passed
                else f"forbidden tools called: {', '.join(violations)}"
            ),
            details={"called": called, "violations": violations},
        )
