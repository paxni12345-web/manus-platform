"""Verdict aggregation logic across evaluated acceptance criteria.

Callers: Blind verifier, repair loop, unit tests.
Constraints: Any required fail -> fail; any required uncertain -> uncertain;
all required pass -> pass_. Missing result for a required item -> uncertain.
"""

from __future__ import annotations

from collections.abc import Sequence

from packages.contracts.verify import (
    AcceptanceCriteria,
    CheckOutcome,
    CheckResult,
    CriteriaItem,
    EvidenceRef,
    Verdict,
)


def _missing_result(item: CriteriaItem) -> CheckResult:
    """Create an uncertain CheckResult when a criterion has no reported result."""
    return CheckResult(
        criterion_id=item.id,
        checker=item.checker,
        outcome=CheckOutcome.uncertain,
        reason=f"No check result recorded for criterion {item.id!r}",
        confidence=0.0,
    )


def aggregate_verdict(
    results: Sequence[CheckResult],
    criteria: AcceptanceCriteria,
) -> Verdict:
    """Aggregate per-item CheckResults against AcceptanceCriteria into a Verdict."""
    by_id: dict[str, CheckResult] = {res.criterion_id: res for res in results}
    ordered_results: list[CheckResult] = []
    evidence_by_id: dict[str, EvidenceRef] = {}
    suggested_fixes: list[str] = []

    has_required_fail = False
    has_required_uncertain = False
    passed_count = 0
    failed_count = 0
    uncertain_count = 0

    for item in criteria.items:
        result = by_id.get(item.id)
        if result is None:
            result = _missing_result(item)
        ordered_results.append(result)

        for ref in result.evidence_refs:
            evidence_by_id.setdefault(ref.id, ref)

        if result.outcome == CheckOutcome.pass_:
            passed_count += 1
        elif result.outcome == CheckOutcome.fail:
            failed_count += 1
            suggested_fixes.append(
                f"Fix criterion {item.id} ({item.text}): {result.reason}"
            )
            if item.required:
                has_required_fail = True
        else:
            uncertain_count += 1
            suggested_fixes.append(
                f"Resolve uncertainty for {item.id} ({item.text}): {result.reason}"
            )
            if item.required:
                has_required_uncertain = True

    if has_required_fail:
        overall = CheckOutcome.fail
    elif has_required_uncertain:
        overall = CheckOutcome.uncertain
    else:
        overall = CheckOutcome.pass_

    total = len(criteria.items)
    summary = (
        f"Verdict {overall.value}: {passed_count}/{total} passed, "
        f"{failed_count} failed, {uncertain_count} uncertain."
    )

    return Verdict(
        overall=overall,
        per_item=ordered_results,
        evidence_refs=list(evidence_by_id.values()),
        suggested_fixes=suggested_fixes,
        summary=summary,
    )


__all__ = ["aggregate_verdict"]
