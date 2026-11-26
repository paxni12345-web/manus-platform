"""Per-language and per-version SDK conformance matrix reporter."""

from __future__ import annotations

import json
from collections.abc import Sequence
from typing import Any, Protocol


class CaseResultLike(Protocol):
    """Structural protocol for a single case result."""

    case_id: str
    passed: bool


class LanguageSummaryLike(Protocol):
    """Structural protocol for a language run summary."""

    language: str
    sdk_version: str
    results: Sequence[CaseResultLike]

    @property
    def passed_count(self) -> int: ...

    @property
    def failed_count(self) -> int: ...


def build_matrix(summaries: Sequence[LanguageSummaryLike]) -> dict[str, Any]:
    """Build a JSON-serializable pass/fail matrix across languages and versions."""
    all_case_ids = sorted({r.case_id for s in summaries for r in s.results})
    rows: list[dict[str, Any]] = []
    for s in summaries:
        total = len(s.results)
        passed = s.passed_count
        failed = s.failed_count
        case_map = {r.case_id: r.passed for r in s.results}
        rows.append(
            {
                "language": s.language,
                "sdk_version": s.sdk_version,
                "passed": passed,
                "failed": failed,
                "total": total,
                "pass_rate": round((passed / total) * 100.0, 2) if total else 0.0,
                "cases": {cid: case_map.get(cid) for cid in all_case_ids},
            }
        )
    return {"case_ids": all_case_ids, "languages": rows}


def render_markdown_table(summaries: Sequence[LanguageSummaryLike]) -> str:
    """Render a Markdown summary table comparing pass/fail counts per SDK."""
    lines = [
        "| Language | Version | Passed | Failed | Total | Pass Rate |",
        "| --- | --- | ---: | ---: | ---: | ---: |",
    ]
    matrix = build_matrix(summaries)
    for row in matrix["languages"]:
        lines.append(
            f"| {row['language']} | {row['sdk_version']} | {row['passed']} "
            f"| {row['failed']} | {row['total']} | {row['pass_rate']:.2f}% |"
        )
    return "\n".join(lines) + "\n"


def render_json_report(summaries: Sequence[LanguageSummaryLike]) -> str:
    """Render the conformance matrix as formatted JSON."""
    return json.dumps(build_matrix(summaries), indent=2, sort_keys=True) + "\n"
