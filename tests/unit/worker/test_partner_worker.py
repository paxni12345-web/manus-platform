"""Unit tests for PartnerWorker: commission aggregation is idempotent."""

from __future__ import annotations

from decimal import Decimal

from apps.worker.partner_worker import OrgUsageRecord, PartnerWorker
from packages.contracts.marketplace import PartnerAccount


def test_partner_worker_commission_is_idempotent() -> None:
    """Re-running commission aggregation for a period yields identical results."""
    partner = PartnerAccount(
        id="p-1",
        org_id="org-p1",
        name="Partner One",
        commission_rate=Decimal("0.20"),
    )
    records = [
        OrgUsageRecord(
            org_id="org-c1", period="2026-11", gross_revenue=Decimal("100.00")
        ),
        OrgUsageRecord(
            org_id="org-c2", period="2026-11", gross_revenue=Decimal("250.00")
        ),
        OrgUsageRecord(
            org_id="org-other", period="2026-11", gross_revenue=Decimal("999.00")
        ),
        OrgUsageRecord(
            org_id="org-c1", period="2026-10", gross_revenue=Decimal("50.00")
        ),
    ]

    worker = PartnerWorker()
    first = worker.compute_commission(
        partner,
        period="2026-11",
        managed_org_ids=["org-c1", "org-c2"],
        usage_records=records,
    )
    second = worker.compute_commission(
        partner,
        period="2026-11",
        managed_org_ids=["org-c1", "org-c2"],
        usage_records=records,
    )

    assert first == second
    assert first.gross_revenue == Decimal("350.00")
    assert first.commission_amount == Decimal("70.00")
    assert first.org_count == 2
