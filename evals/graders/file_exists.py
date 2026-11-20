"""Grader verifying required workspace file paths, non-empty size, or glob counts.

Callers: evals/runner.py and unit tests.
Constraints: Pure filesystem checks inside ctx.workspace_dir; zero network calls.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from evals.grader_base import EvalTargetContext, GradeResult, resolve_workspace_path


class FileExistsGrader:
    """Checks single `path`, list `paths`, `non_empty`, and `glob`/`exact_count`."""

    grader_type = "file_exists"

    async def grade(
        self, ctx: EvalTargetContext, params: Mapping[str, Any]
    ) -> GradeResult:
        """Verify workspace artifacts exist and optionally meet size/count rules."""
        non_empty = bool(params.get("non_empty", False))
        glob_pat = params.get("glob")
        if isinstance(glob_pat, str) and glob_pat.strip():
            return _check_glob(ctx, glob_pat.strip(), params, non_empty)

        raw_paths: list[str] = []
        if isinstance(params.get("path"), str):
            raw_paths.append(params["path"])
        if isinstance(params.get("paths"), list | tuple):
            raw_paths.extend(str(item) for item in params["paths"])
        if not raw_paths:
            return GradeResult(
                grader_type=self.grader_type,
                passed=False,
                score=0.0,
                notes="Missing 'path', 'paths', or 'glob' parameter",
            )

        missing: list[str] = []
        empty: list[str] = []
        present: list[str] = []
        for raw in raw_paths:
            target = resolve_workspace_path(ctx.workspace_dir, raw)
            if not target.is_file():
                missing.append(raw)
            elif non_empty and target.stat().st_size == 0:
                empty.append(raw)
            else:
                present.append(raw)

        passed = not missing and not empty
        score = len(present) / len(raw_paths)
        notes = (
            f"All {len(present)} file(s) verified"
            if passed
            else f"missing={missing}, empty={empty}"
        )
        return GradeResult(
            grader_type=self.grader_type,
            passed=passed,
            score=round(score, 4),
            notes=notes,
            details={"present": present, "missing": missing, "empty": empty},
        )


def _check_glob(
    ctx: EvalTargetContext, pattern: str, params: Mapping[str, Any], non_empty: bool
) -> GradeResult:
    matches = sorted(p for p in ctx.workspace_dir.glob(pattern) if p.is_file())
    if non_empty:
        matches = [p for p in matches if p.stat().st_size > 0]
    count = len(matches)
    exact_count = params.get("exact_count")
    min_count = params.get("min_count", 1 if exact_count is None else 0)
    passed = (
        (count == int(exact_count))
        if exact_count is not None
        else count >= int(min_count)
    )
    denom = int(exact_count) if exact_count is not None else max(1, int(min_count))
    score = 1.0 if passed else min(0.99, count / max(1, denom))
    return GradeResult(
        grader_type="file_exists",
        passed=passed,
        score=round(score, 4),
        notes=f"glob {pattern!r} matched {count} file(s)",
        details={"matched": [p.name for p in matches], "count": count},
    )
