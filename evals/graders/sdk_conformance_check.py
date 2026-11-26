"""Grader reading SDK conformance matrix reports and enforcing pass thresholds.

Callers: evals/runner.py and SDK conformance eval tasks.
Constraints: Pure Python + stdlib; <= 160 LOC; no invalid `sdk-conformance` import.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

from evals.grader_base import (
    EvalTargetContext,
    GradeResult,
    resolve_fixture_path,
    resolve_workspace_path,
)


def _load_report(ctx: EvalTargetContext, params: Mapping[str, Any]) -> dict[str, Any]:
    raw_extra = ctx.extra.get("conformance_report")
    if isinstance(raw_extra, Mapping):
        return dict(raw_extra)
    raw_path = params.get("report_path") or params.get("path")
    if isinstance(raw_path, str) and raw_path.strip():
        candidate = resolve_workspace_path(ctx.workspace_dir, raw_path.strip())
        if not candidate.is_file():
            candidate = resolve_fixture_path(ctx, raw_path.strip())
        if candidate.is_file():
            loaded = json.loads(candidate.read_text("utf-8"))
            if isinstance(loaded, dict):
                return loaded
    return {}


class SdkConformanceCheckGrader:
    """Validates SDK conformance report pass rates and required languages."""

    grader_type = "sdk_conformance_check"

    async def grade(
        self, ctx: EvalTargetContext, params: Mapping[str, Any]
    ) -> GradeResult:
        """Inspect JSON conformance matrix for pass_rate, failures, and languages."""
        report = _load_report(ctx, params)
        languages = report.get("languages")
        if not isinstance(languages, list) or not languages:
            return GradeResult(
                grader_type=self.grader_type,
                passed=False,
                score=0.0,
                notes="missing or empty SDK conformance report",
            )

        min_pass_rate = float(params.get("min_pass_rate", 100.0))
        max_failed = int(params.get("max_failed", 0))
        required_langs = {
            str(lang).strip().lower()
            for lang in (params.get("required_languages") or ())
            if str(lang).strip()
        }

        failures: list[str] = []
        seen_langs: set[str] = set()
        for row in languages:
            if not isinstance(row, Mapping):
                continue
            lang = str(row.get("language", "")).strip()
            seen_langs.add(lang.lower())
            pass_rate = float(row.get("pass_rate", 0.0))
            failed = int(row.get("failed", 0))
            if pass_rate < min_pass_rate:
                failures.append(
                    f"{lang}: pass_rate {pass_rate:.2f}% < {min_pass_rate:.2f}%"
                )
            if failed > max_failed:
                failures.append(f"{lang}: failed={failed} > max {max_failed}")

        missing_langs = sorted(required_langs - seen_langs)
        if missing_langs:
            failures.append(f"missing required SDK languages: {missing_langs}")

        passed = not failures
        return GradeResult(
            grader_type=self.grader_type,
            passed=passed,
            score=1.0 if passed else 0.0,
            notes="sdk conformance check passed" if passed else "; ".join(failures),
            details={"languages": sorted(seen_langs), "failures": failures},
        )


__all__ = ["SdkConformanceCheckGrader"]
