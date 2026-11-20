"""Grader asserting regex patterns, forbidden patterns, match counts, and line counts.

Callers: evals/runner.py and unit tests.
Constraints: Evaluates workspace files, PDFs, or runtime summary/events offline.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from evals.grader_base import EvalTargetContext, GradeResult, extract_target_text


class ContainsTextGrader:
    """Checks `patterns`, `forbidden_patterns`, `regex`+`min_matches`, `line_count`."""

    grader_type = "contains_text"

    async def grade(
        self, ctx: EvalTargetContext, params: Mapping[str, Any]
    ) -> GradeResult:
        """Evaluate all text assertions against the extracted target string."""
        text, err = extract_target_text(ctx, params)
        if err is not None:
            return GradeResult(
                grader_type=self.grader_type, passed=False, score=0.0, notes=err
            )

        flags = re.MULTILINE | (
            0 if bool(params.get("case_sensitive", True)) else re.IGNORECASE
        )
        failures: list[str] = []
        total_checks = 0
        passed_checks = 0

        for pat in params.get("patterns") or ():
            total_checks += 1
            if re.search(str(pat), text, flags):
                passed_checks += 1
            else:
                failures.append(f"missing pattern {pat!r}")

        for pat in params.get("forbidden_patterns") or ():
            total_checks += 1
            if not re.search(str(pat), text, flags):
                passed_checks += 1
            else:
                failures.append(f"forbidden pattern matched {pat!r}")

        if isinstance(params.get("regex"), str):
            total_checks += 1
            min_matches = int(params.get("min_matches", 1))
            hits = len(re.findall(params["regex"], text, flags))
            if hits >= min_matches:
                passed_checks += 1
            else:
                failures.append(f"regex matched {hits} < {min_matches}")

        if params.get("line_count") is not None:
            total_checks += 1
            expected_lines = int(params["line_count"])
            actual_lines = len(text.splitlines())
            if actual_lines == expected_lines:
                passed_checks += 1
            else:
                failures.append(f"line_count {actual_lines} != {expected_lines}")

        if total_checks == 0:
            return GradeResult(
                grader_type=self.grader_type,
                passed=bool(text.strip()),
                score=1.0 if text.strip() else 0.0,
                notes="Checked non-empty text fallback",
            )

        passed = not failures
        score = passed_checks / total_checks
        notes = (
            f"{passed_checks}/{total_checks} text checks passed"
            if passed
            else "; ".join(failures)
        )
        return GradeResult(
            grader_type=self.grader_type,
            passed=passed,
            score=round(score, 4),
            notes=notes,
            details={
                "checks": total_checks,
                "passed": passed_checks,
                "failures": failures,
            },
        )
