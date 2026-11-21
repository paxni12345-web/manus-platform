"""Grader verifying that claims in reports/answers include valid citations.

Callers: evals/runner.py and unit tests.
Constraints: Pure Python + stdlib; <140 LOC; zero network calls.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from evals.grader_base import EvalTargetContext, GradeResult, extract_target_text

_CITATION_RE = re.compile(
    r"(\[\d+\]|https?://[^\s\)\]]+|\[source:[^\]]+\]|\(p\.\s*\d+\)|หน้า\s*\d+)",
    re.IGNORECASE,
)


class CitationCheckGrader:
    """Checks presence of citations and validates cited sources against fixtures."""

    grader_type = "citation_check"

    async def grade(
        self, ctx: EvalTargetContext, params: Mapping[str, Any]
    ) -> GradeResult:
        """Verify citation count and optional allowed source membership."""
        text, err = extract_target_text(ctx, params)
        if err is not None:
            return GradeResult(
                grader_type=self.grader_type, passed=False, score=0.0, notes=err
            )

        matches = _CITATION_RE.findall(text)
        min_citations = int(params.get("min_citations", 1))
        failures: list[str] = []

        if len(matches) < min_citations:
            failures.append(f"citations {len(matches)} < {min_citations}")

        allowed = [str(s) for s in (params.get("allowed_sources") or ())]
        if allowed:
            cited_urls = [m for m in matches if m.startswith("http")]
            bad = [u for u in cited_urls if not any(u.startswith(a) for a in allowed)]
            if bad:
                failures.append(f"unrecognized sources: {', '.join(bad[:3])}")

        if bool(params.get("require_per_claim", False)):
            claims = [
                line.strip()
                for line in text.splitlines()
                if line.strip() and not line.strip().startswith("#")
            ]
            uncited = [c for c in claims if not _CITATION_RE.search(c)]
            if uncited:
                failures.append(f"{len(uncited)} uncited claim line(s)")

        passed = not failures
        score = (
            1.0
            if passed
            else max(
                0.0, round(min(1.0, len(matches) / max(1, min_citations)) * 0.5, 4)
            )
        )
        return GradeResult(
            grader_type=self.grader_type,
            passed=passed,
            score=score,
            notes="citation check passed" if passed else "; ".join(failures),
            details={"citation_count": len(matches), "samples": matches[:5]},
        )
