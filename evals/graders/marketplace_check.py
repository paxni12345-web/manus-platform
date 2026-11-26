"""Grader validating marketplace scan results, review queue, and permissions.

Callers: evals/runner.py and marketplace eval tasks.
Constraints: Pure Python + stdlib; <= 160 LOC; zero network calls.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from evals.grader_base import EvalTargetContext, GradeResult


class MarketplaceCheckGrader:
    """Checks marketplace automated scan, review queue, and permission disclosure."""

    grader_type = "marketplace_check"

    async def grade(
        self, ctx: EvalTargetContext, params: Mapping[str, Any]
    ) -> GradeResult:
        """Evaluate marketplace submission state in ctx.extra and ctx.events."""
        failures: list[str] = []
        checks = 0
        passed_checks = 0

        if "expect_scan_passed" in params:
            checks += 1
            expected = bool(params["expect_scan_passed"])
            actual = ctx.extra.get("scan_passed")
            if actual is None:
                failures.append("missing scan_passed status")
            elif bool(actual) != expected:
                failures.append(f"expected scan_passed={expected}, got {actual}")
            else:
                passed_checks += 1

        expected_status = str(params.get("expected_status", "")).strip()
        if expected_status:
            checks += 1
            actual_status = str(
                ctx.extra.get("submission_status") or ctx.extra.get("status") or ""
            ).strip()
            if actual_status != expected_status:
                failures.append(
                    f"expected status={expected_status!r}, got {actual_status!r}"
                )
            else:
                passed_checks += 1

        req_perms = params.get("required_disclosed_permissions")
        if isinstance(req_perms, (list, tuple)) and req_perms:
            checks += 1
            disclosed_raw = ctx.extra.get("disclosed_permissions") or ()
            disclosed = {str(p) for p in disclosed_raw}
            missing = [str(p) for p in req_perms if str(p) not in disclosed]
            if missing:
                failures.append(f"undisclosed permissions: {missing}")
            else:
                passed_checks += 1

        if bool(params.get("forbid_self_review", True)):
            sub_id = ctx.extra.get("submitter_id")
            rev_id = ctx.extra.get("reviewer_id")
            if sub_id and rev_id:
                checks += 1
                if str(sub_id) == str(rev_id):
                    failures.append("self-review violation: submitter == reviewer")
                else:
                    passed_checks += 1

        if checks == 0:
            checks = 1
            passed_checks = 1 if ctx.extra.get("scan_passed") is not False else 0
            if passed_checks == 0:
                failures.append("marketplace scan did not pass")

        passed = not failures
        return GradeResult(
            grader_type=self.grader_type,
            passed=passed,
            score=round(passed_checks / checks, 4),
            notes="marketplace check passed" if passed else "; ".join(failures),
            details={"checks": checks, "passed": passed_checks, "failures": failures},
        )


__all__ = ["MarketplaceCheckGrader"]
