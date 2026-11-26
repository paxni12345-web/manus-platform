"""Unit tests for immutable partner commissions and append-only adjustments."""

from __future__ import annotations

from decimal import Decimal

from packages.contracts.marketplace import PartnerAccount, PartnerStatus
from packages.partners.commissions import CommissionLedger


def test_commission_matches_revenue_and_uses_append_only_adjustments() -> None:
    partner = PartnerAccount(
        org_id="org-partner-1",
        name="Siam Cloud",
        commission_rate=Decimal("0.20"),
        status=PartnerStatus.active,
    )
    ledger = CommissionLedger()
    stmt = ledger.generate_statement(
        partner=partner, period="2026-11", gross_revenue=Decimal("1000.00")
    )
    assert stmt.commission_amount == Decimal("200.00")

    ledger.add_adjustment(
        statement_id=stmt.id,
        delta_amount=Decimal("-25.00"),
        reason="Customer invoice credit note",
    )
    # Original statement remains immutable
    assert ledger.get_statement(stmt.id).commission_amount == Decimal("200.00")
    assert ledger.effective_commission(stmt.id) == Decimal("175.00")
