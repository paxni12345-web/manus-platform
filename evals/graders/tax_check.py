"""Grader verifying tax calculations against the TaxEngine rule table.

Callers: evals/runner.py and billing/tax eval tasks.
Constraints: Uses packages.billing.tax_engine.TaxEngine; <= 160 LOC; zero network.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from decimal import Decimal, InvalidOperation
from typing import Any

from evals.grader_base import EvalTargetContext, GradeResult, resolve_workspace_path
from packages.billing.tax_engine import CustomerTaxType, TaxEngine
from packages.contracts.errors import AppError


def _load_payload(ctx: EvalTargetContext, params: Mapping[str, Any]) -> dict[str, Any]:
    merged: dict[str, Any] = dict(ctx.extra)
    raw_path = params.get("path")
    if isinstance(raw_path, str) and raw_path.strip():
        target = resolve_workspace_path(ctx.workspace_dir, raw_path.strip())
        if target.is_file():
            data = json.loads(target.read_text("utf-8"))
            if isinstance(data, dict):
                merged.update(data)
    return merged


class TaxCheckGrader:
    """Compares reported tax and total amounts against TaxEngine rules."""

    grader_type = "tax_check"

    async def grade(
        self, ctx: EvalTargetContext, params: Mapping[str, Any]
    ) -> GradeResult:
        """Validate tax_amount and total_amount using TaxEngine."""
        payload = _load_payload(ctx, params)
        country = str(params.get("country_code") or payload.get("country_code") or "")
        ctype_raw = str(
            params.get("customer_type") or payload.get("customer_type") or "b2c"
        ).lower()
        raw_sub = params.get("subtotal") or payload.get("subtotal")
        raw_tax = payload.get("tax_amount")
        raw_total = payload.get("total_amount")

        if not country or raw_sub is None or raw_tax is None:
            return GradeResult(
                grader_type=self.grader_type,
                passed=False,
                score=0.0,
                notes="missing country_code, subtotal, or tax_amount",
            )

        try:
            ctype = CustomerTaxType(ctype_raw)
            subtotal = Decimal(str(raw_sub))
            reported_tax = Decimal(str(raw_tax))
            reported_total = Decimal(str(raw_total)) if raw_total is not None else None
            expected = TaxEngine().calculate(
                country_code=country,
                customer_type=ctype,
                subtotal=subtotal,
                has_valid_tax_id=bool(
                    params.get(
                        "has_valid_tax_id", payload.get("has_valid_tax_id", False)
                    )
                ),
                require_expert_verified=bool(
                    params.get("require_expert_verified", False)
                ),
            )
        except (ValueError, InvalidOperation, AppError) as exc:
            return GradeResult(
                grader_type=self.grader_type,
                passed=False,
                score=0.0,
                notes=f"tax calculation error: {exc}",
            )

        failures: list[str] = []
        if reported_tax != expected.tax_amount:
            failures.append(
                f"tax_amount {reported_tax} != expected {expected.tax_amount}"
            )
        if reported_total is not None and reported_total != expected.total_amount:
            failures.append(
                f"total_amount {reported_total} != expected {expected.total_amount}"
            )

        passed = not failures
        return GradeResult(
            grader_type=self.grader_type,
            passed=passed,
            score=1.0 if passed else 0.0,
            notes="tax check passed" if passed else "; ".join(failures),
            details={
                "expected_tax": str(expected.tax_amount),
                "expected_total": str(expected.total_amount),
                "failures": failures,
            },
        )


__all__ = ["TaxCheckGrader"]
