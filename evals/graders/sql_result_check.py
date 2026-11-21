"""Grader comparing SQL query results (JSON or CSV) against expected rows.

Callers: evals/runner.py and unit tests.
Constraints: Pure Python + stdlib; <150 LOC; zero network calls.
"""

from __future__ import annotations

import csv
import io
import json
from collections.abc import Mapping
from typing import Any

from evals.grader_base import EvalTargetContext, GradeResult, extract_target_text


def _normalize_val(v: Any) -> Any:
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return round(float(v), 4)
    if isinstance(v, str):
        s = v.strip()
        try:
            return round(float(s), 4)
        except ValueError:
            return s
    return v


def _normalize_rows(rows: list[Any]) -> list[tuple[tuple[str, Any], ...]]:
    norm: list[tuple[tuple[str, Any], ...]] = []
    for row in rows:
        if isinstance(row, Mapping):
            items = tuple(sorted((str(k), _normalize_val(v)) for k, v in row.items()))
            norm.append(items)
        elif isinstance(row, (list, tuple)):
            items = tuple((str(i), _normalize_val(v)) for i, v in enumerate(row))
            norm.append(items)
    return norm


def _parse_rows(text: str) -> list[Any]:
    stripped = text.strip()
    if stripped.startswith("[") or stripped.startswith("{"):
        data = json.loads(stripped)
        if isinstance(data, Mapping) and "rows" in data:
            return list(data["rows"])
        if isinstance(data, list):
            return data
        return [data]
    reader = csv.DictReader(io.StringIO(stripped))
    return list(reader)


class SqlResultCheckGrader:
    """Compares SQL output rows in workspace file or summary against expected rows."""

    grader_type = "sql_result_check"

    async def grade(
        self, ctx: EvalTargetContext, params: Mapping[str, Any]
    ) -> GradeResult:
        """Compare parsed actual rows with `params['expected_rows']`."""
        text, err = extract_target_text(ctx, params)
        if err is not None:
            return GradeResult(
                grader_type=self.grader_type, passed=False, score=0.0, notes=err
            )
        try:
            actual_raw = _parse_rows(text)
        except Exception as exc:
            return GradeResult(
                grader_type=self.grader_type,
                passed=False,
                score=0.0,
                notes=f"Failed to parse SQL output: {exc}",
            )

        expected_raw = list(params.get("expected_rows") or ())
        actual = _normalize_rows(actual_raw)
        expected = _normalize_rows(expected_raw)

        ordered = bool(params.get("ordered", False))
        passed = actual == expected if ordered else sorted(actual) == sorted(expected)
        return GradeResult(
            grader_type=self.grader_type,
            passed=passed,
            score=1.0 if passed else 0.0,
            notes=(
                f"SQL result matched ({len(actual)} rows)"
                if passed
                else f"SQL mismatch: got {len(actual)} rows, expected {len(expected)}"
            ),
            details={"actual_count": len(actual), "expected_count": len(expected)},
        )
