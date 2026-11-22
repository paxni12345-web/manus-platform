"""Coverage matrix matching user sub-requirements against deliverables and report.

Callers: Verification pipeline, deterministic completeness checker.
Constraints: Pure stdlib + pydantic + contracts; zero agent_core runtime or DB imports.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.verify import CheckOutcome, CheckResult

_TOKEN_RE = re.compile(r"[A-Za-z0-9_]{3,}|[ก-๙]{2,}")


class SubRequirement(BaseModel):
    """Explicit user sub-requirement to verify against deliverables and report."""

    model_config = ConfigDict(frozen=True)

    id: str = Field(min_length=1, max_length=128)
    description: str = Field(min_length=1, max_length=1000)
    keywords: list[str] = Field(default_factory=list)
    required_deliverable: str | None = Field(default=None, max_length=512)
    required: bool = True


class CoverageEntry(BaseModel):
    """Single row in the requirement coverage matrix."""

    model_config = ConfigDict(frozen=True)

    requirement_id: str
    description: str
    covered: bool
    matched_in: list[str] = Field(default_factory=list)
    missing_reason: str | None = None


class CoverageMatrix(BaseModel):
    """Aggregated coverage matrix across all sub-requirements."""

    model_config = ConfigDict(frozen=True)

    entries: list[CoverageEntry] = Field(default_factory=list)
    total: int = 0
    covered_count: int = 0
    missing_ids: list[str] = Field(default_factory=list)
    coverage_ratio: float = 1.0


def _match_deliverable(target: str, deliverables: Sequence[str]) -> bool:
    norm_target = target.strip().lower()
    return any(
        norm_target == d.strip().lower() or d.strip().lower().endswith(norm_target)
        for d in deliverables
    )


def _extract_terms(req: SubRequirement) -> list[str]:
    if req.keywords:
        return [kw.strip().lower() for kw in req.keywords if kw.strip()]
    return [tok.lower() for tok in _TOKEN_RE.findall(req.description)]


def check_completeness(
    requirements: Sequence[SubRequirement],
    report_text: str,
    deliverables: Sequence[str] = (),
    *,
    criterion_id: str = "completeness",
) -> tuple[CoverageMatrix, CheckResult]:
    """Build coverage matrix and return CheckResult flagging any missing item."""
    if not requirements:
        matrix = CoverageMatrix()
        return matrix, CheckResult(
            criterion_id=criterion_id,
            checker="completeness_check",
            outcome=CheckOutcome.pass_,
            reason="No sub-requirements specified.",
            confidence=1.0,
        )

    haystack = (report_text + "\n" + "\n".join(deliverables)).lower()
    entries: list[CoverageEntry] = []
    missing_required_ids: list[str] = []
    all_missing_ids: list[str] = []

    for req in requirements:
        matched_in: list[str] = []
        deliv_ok = True
        if req.required_deliverable is not None:
            deliv_ok = _match_deliverable(req.required_deliverable, deliverables)
            if deliv_ok:
                matched_in.append(f"deliverable:{req.required_deliverable}")

        terms = _extract_terms(req)
        matched_terms = [t for t in terms if t in haystack]
        text_ok = True if not terms else len(matched_terms) > 0
        if matched_terms:
            matched_in.append("report:" + ",".join(matched_terms[:3]))

        covered = deliv_ok and text_ok
        missing_reason: str | None = None
        if not covered:
            reasons: list[str] = []
            if not deliv_ok:
                reasons.append(f"missing deliverable '{req.required_deliverable}'")
            if not text_ok:
                reasons.append("no matching keywords found in report")
            missing_reason = "; ".join(reasons)
            all_missing_ids.append(req.id)
            if req.required:
                missing_required_ids.append(req.id)

        entries.append(
            CoverageEntry(
                requirement_id=req.id,
                description=req.description,
                covered=covered,
                matched_in=matched_in,
                missing_reason=missing_reason,
            )
        )

    total = len(entries)
    covered_count = sum(1 for e in entries if e.covered)
    matrix = CoverageMatrix(
        entries=entries,
        total=total,
        covered_count=covered_count,
        missing_ids=all_missing_ids,
        coverage_ratio=covered_count / total if total else 1.0,
    )

    if missing_required_ids:
        result = CheckResult(
            criterion_id=criterion_id,
            checker="completeness_check",
            outcome=CheckOutcome.fail,
            reason=(
                f"Missing {len(missing_required_ids)} required sub-requirement(s): "
                + ", ".join(missing_required_ids)
            ),
            confidence=1.0,
        )
    else:
        result = CheckResult(
            criterion_id=criterion_id,
            checker="completeness_check",
            outcome=CheckOutcome.pass_,
            reason=f"Covered {covered_count}/{total} sub-requirement(s).",
            confidence=1.0,
        )

    return matrix, result


__all__ = [
    "CoverageEntry",
    "CoverageMatrix",
    "SubRequirement",
    "check_completeness",
]
