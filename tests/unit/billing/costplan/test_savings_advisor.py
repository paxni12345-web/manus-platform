"""Unit tests for packages/billing/costplan/savings_advisor.py."""

from __future__ import annotations

from decimal import Decimal

from packages.billing.costplan.savings_advisor import SavingsCandidate, advise_savings
from packages.contracts.costplan import CostEstimate


def test_savings_advisor_never_suggests_weakening_security_or_verify() -> None:
    """Unsafe or verification-skipping candidates are strictly filtered out."""
    estimate = CostEstimate(
        min_usd=Decimal("0.50"),
        likely_usd=Decimal("1.00"),
        max_usd=Decimal("1.50"),
    )
    candidates = [
        SavingsCandidate(
            id="skip_verify",
            title="Skip verification checks",
            estimated_savings_usd=Decimal("0.30"),
            tradeoff="Faster but unverified",
            affects_security_or_verify=True,
        ),
        SavingsCandidate(
            id="disable_sandbox_flag",
            title="Disable sandbox isolation",
            estimated_savings_usd=Decimal("0.20"),
            tradeoff="Lower overhead",
            affects_security_or_verify=False,
        ),
        SavingsCandidate(
            id="use_prompt_cache",
            title="Use prompt cache",
            estimated_savings_usd=Decimal("0.15"),
            tradeoff="Requires stable prefix",
            affects_security_or_verify=False,
        ),
    ]
    tips = advise_savings(estimate, candidates=candidates)
    assert [t.id for t in tips] == ["use_prompt_cache"]
    assert all(t.preserves_safety_and_verify for t in tips)
