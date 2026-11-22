"""Checker numbers_recompute: independently recompute sums, ratios, and formulas.

Callers: BlindVerifier, CheckerRegistry, unit tests.
Constraints: Deterministic, offline-safe, read-only; uses Decimal via numeric_recompute.
"""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal
from pathlib import Path

from packages.agent_core.verify.checker_registry import CheckerMeta
from packages.agent_core.verify.numeric_recompute import (
    NumericCheck,
    to_decimal,
    verify_formula,
    verify_percentage,
    verify_ratio,
    verify_sum,
)
from packages.contracts.verify import (
    CheckerRisk,
    CheckOutcome,
    CheckResult,
    CriteriaItem,
    EvidenceRef,
)


def _run_single_check(spec: dict[str, object], default_tol: Decimal) -> NumericCheck:
    op = str(spec.get("op", "sum")).lower()
    label = str(spec.get("label", op))
    tol = to_decimal(str(spec.get("tolerance", default_tol)))

    if op == "sum":
        raw_vals = spec.get("values", [])
        vals = [str(v) for v in raw_vals] if isinstance(raw_vals, list) else []
        return verify_sum(
            vals, str(spec.get("expected", 0)), tolerance=tol, label=label
        )

    if op == "percentage":
        return verify_percentage(
            str(spec.get("part", 0)),
            str(spec.get("total", 0)),
            str(spec.get("expected", 0)),
            tolerance=tol,
            label=label,
        )

    if op == "ratio":
        return verify_ratio(
            str(spec.get("numerator", 0)),
            str(spec.get("denominator", 0)),
            str(spec.get("expected", 0)),
            tolerance=tol,
            label=label,
        )

    if op == "formula":
        raw_cells = spec.get("cells")
        cells: dict[str, str] | None = (
            {str(k): str(v) for k, v in raw_cells.items()}
            if isinstance(raw_cells, dict)
            else None
        )
        return verify_formula(
            str(spec.get("formula", "")),
            str(spec.get("expected", 0)),
            cells=cells,
            tolerance=tol,
            label=label,
        )

    return NumericCheck(
        label=label,
        passed=False,
        expected=Decimal(0),
        actual=None,
        reason=f"Unsupported numeric check op '{op}'.",
    )


class NumbersRecomputeChecker:
    """Recompute key numeric figures independently using Decimal arithmetic."""

    def __init__(self) -> None:
        self._meta = CheckerMeta(
            id="numbers_recompute",
            risk=CheckerRisk.low,
            est_cost_usd=Decimal("0"),
            timeout_s=5.0,
            description=(
                "Independently recompute sums, percentages, ratios, and formulas."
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
        """Evaluate all numeric recomputation checks specified in criterion.params."""
        del evidence, workspace_root
        raw_checks = criterion.params.get("checks")
        if not isinstance(raw_checks, list) or not raw_checks:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.uncertain,
                reason="No numeric recomputation checks provided in criterion params.",
                confidence=0.0,
            )

        default_tol = to_decimal(str(criterion.params.get("tolerance", "0.01")))
        passed_count = 0
        for item in raw_checks:
            if not isinstance(item, dict):
                continue
            try:
                res = _run_single_check(item, default_tol)
            except ValueError as exc:
                label = str(item.get("label", "unknown"))
                return CheckResult(
                    criterion_id=criterion.id,
                    checker=self._meta.id,
                    outcome=CheckOutcome.fail,
                    reason=f"Invalid numeric input for '{label}': {exc}",
                    location=f"calc:{label}",
                    confidence=1.0,
                )
            if not res.passed:
                return CheckResult(
                    criterion_id=criterion.id,
                    checker=self._meta.id,
                    outcome=CheckOutcome.fail,
                    reason=res.reason,
                    location=f"calc:{res.label}",
                    confidence=1.0,
                )
            passed_count += 1

        return CheckResult(
            criterion_id=criterion.id,
            checker=self._meta.id,
            outcome=CheckOutcome.pass_,
            reason=f"All {passed_count} numeric recomputation(s) matched.",
            confidence=1.0,
        )


__all__ = ["NumbersRecomputeChecker"]
