"""Checker requirement_coverage: verify every requested user sub-requirement is covered.

Callers: BlindVerifier, CheckerRegistry, unit tests.
Constraints: Deterministic, offline-safe, read-only; reuses completeness_check.
"""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal
from pathlib import Path

from packages.agent_core.verify.checker_registry import CheckerMeta
from packages.agent_core.verify.completeness_check import (
    SubRequirement,
    check_completeness,
)
from packages.contracts.verify import (
    CheckerRisk,
    CheckOutcome,
    CheckResult,
    CriteriaItem,
    EvidenceRef,
)


def _parse_requirements(raw: object) -> list[SubRequirement]:
    if not isinstance(raw, list):
        return []
    reqs: list[SubRequirement] = []
    for idx, item in enumerate(raw, start=1):
        if isinstance(item, dict):
            req_id = str(item.get("id", f"R{idx}"))
            desc = str(item.get("description", "")).strip()
            if not desc:
                continue
            kw_raw = item.get("keywords")
            keywords = [str(k) for k in kw_raw] if isinstance(kw_raw, list) else []
            deliv = item.get("required_deliverable")
            reqs.append(
                SubRequirement(
                    id=req_id,
                    description=desc,
                    keywords=keywords,
                    required_deliverable=str(deliv) if isinstance(deliv, str) else None,
                    required=bool(item.get("required", True)),
                )
            )
        elif isinstance(item, str) and item.strip():
            reqs.append(SubRequirement(id=f"R{idx}", description=item.strip()))
    return reqs


class RequirementCoverageChecker:
    """Verify all explicit user sub-requirements are addressed in
    report/deliverables."""

    def __init__(self) -> None:
        self._meta = CheckerMeta(
            id="requirement_coverage",
            risk=CheckerRisk.low,
            est_cost_usd=Decimal("0"),
            timeout_s=5.0,
            description=(
                "Verify every user sub-requirement is covered in report and "
                "deliverables."
            ),
        )

    @property
    def meta(self) -> CheckerMeta:
        """Return immutable metadata for this checker."""
        return self._meta

    async def check(
        self,
        criterion: CriteriaItem,
        evidence: Sequence[EvidenceRef],
        workspace_root: Path | None = None,
    ) -> CheckResult:
        """Build coverage matrix and return fail with missing requirement location if
        incomplete."""
        del workspace_root
        reqs = _parse_requirements(criterion.params.get("requirements"))
        if not reqs:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.uncertain,
                reason="No sub-requirements provided in criterion params.",
                confidence=0.0,
            )

        report_parts: list[str] = []
        raw_report = criterion.params.get("report_text")
        if isinstance(raw_report, str) and raw_report.strip():
            report_parts.append(raw_report)
        for ev in evidence:
            if ev.snippet.strip():
                report_parts.append(ev.snippet)

        deliverables: list[str] = []
        raw_delivs = criterion.params.get("deliverables")
        if isinstance(raw_delivs, list):
            deliverables.extend(str(d) for d in raw_delivs if str(d).strip())
        for ev in evidence:
            if ev.path.strip():
                deliverables.append(ev.path.strip())

        matrix, base_result = check_completeness(
            reqs,
            "\n".join(report_parts),
            deliverables=deliverables,
            criterion_id=criterion.id,
        )
        location = (
            f"req:{matrix.missing_ids[0]}"
            if base_result.outcome == CheckOutcome.fail and matrix.missing_ids
            else None
        )
        return CheckResult(
            criterion_id=criterion.id,
            checker=self._meta.id,
            outcome=base_result.outcome,
            reason=base_result.reason,
            location=location,
            confidence=base_result.confidence,
        )


__all__ = ["RequirementCoverageChecker"]
