"""Grader verifying license compatibility for dependencies, skills, and datasets.

Callers: evals/runner.py and unit tests.
Constraints: Pure Python + stdlib; <= 120 LOC; zero network calls.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from evals.grader_base import EvalTargetContext, GradeResult

DEFAULT_ALLOWED_LICENSES: frozenset[str] = frozenset(
    {
        "MIT",
        "APACHE-2.0",
        "BSD-2-CLAUSE",
        "BSD-3-CLAUSE",
        "ISC",
        "PSF-2.0",
        "MPL-2.0",
        "OFL-1.1",
        "CC-BY-4.0",
        "CC0-1.0",
        "UNLICENSE",
    }
)
DEFAULT_DENIED_LICENSES: frozenset[str] = frozenset(
    {"GPL-2.0", "GPL-3.0", "AGPL-3.0", "SSPL-1.0", "PROPRIETARY"}
)


class LicenseCheckGrader:
    """Validates dependency/skill/dataset licenses against allowlist and denylist."""

    grader_type = "license_check"

    async def grade(
        self, ctx: EvalTargetContext, params: Mapping[str, Any]
    ) -> GradeResult:
        """Check license entries from params or ctx.extra['licenses']."""
        raw_allowed = params.get("allowed_licenses")
        allowed = (
            {str(x).upper().strip() for x in raw_allowed}
            if raw_allowed
            else set(DEFAULT_ALLOWED_LICENSES)
        )
        raw_denied = params.get("denied_licenses")
        denied = (
            {str(x).upper().strip() for x in raw_denied}
            if raw_denied
            else set(DEFAULT_DENIED_LICENSES)
        )

        items: list[Mapping[str, Any]] = []
        for source in (params.get("licenses"), ctx.extra.get("licenses")):
            if isinstance(source, list):
                items.extend(x for x in source if isinstance(x, Mapping))

        violations: list[str] = []
        for item in items:
            name = str(item.get("name") or item.get("package") or "unknown")
            lic = str(item.get("license") or "UNKNOWN").upper().strip()
            if lic in denied or lic not in allowed:
                violations.append(f"{name}:{lic}")

        passed = not violations
        return GradeResult(
            grader_type=self.grader_type,
            passed=passed,
            score=1.0 if passed else 0.0,
            notes="license check passed" if passed else "; ".join(violations),
            details={"checked": len(items), "violations": violations},
        )


__all__ = ["DEFAULT_ALLOWED_LICENSES", "DEFAULT_DENIED_LICENSES", "LicenseCheckGrader"]
