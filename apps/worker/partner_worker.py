"""Background worker for aggregating partner child-org usage and commissions.

Callers: apps.worker.main and test_partner_worker.
Constraints: Idempotent per (partner_id, period); re-runs produce identical summaries.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from packages.contracts.marketplace import PartnerAccount


@dataclass(frozen=True, slots=True)
class OrgUsageRecord:
    """Metered usage revenue for one child organization in a billing period."""

    org_id: str
    period: str
    gross_revenue: Decimal


@dataclass(frozen=True, slots=True)
class PartnerCommissionSummary:
    """Idempotent commission calculation for a partner in a billing period."""

    partner_id: str
    period: str
    gross_revenue: Decimal
    commission_amount: Decimal
    org_count: int


class PartnerWorker:
    """Aggregates child-org usage and computes partner commissions idempotently."""

    def __init__(self) -> None:
        self._snapshots: dict[tuple[str, str], PartnerCommissionSummary] = {}

    def compute_commission(
        self,
        partner: PartnerAccount,
        *,
        period: str,
        managed_org_ids: Sequence[str],
        usage_records: Sequence[OrgUsageRecord],
    ) -> PartnerCommissionSummary:
        """Compute and cache an idempotent commission summary for a partner period."""
        key = (partner.id, period)
        org_set = set(managed_org_ids)
        seen_orgs: set[str] = set()
        gross = Decimal("0.00")

        for rec in usage_records:
            if rec.period != period or rec.org_id not in org_set:
                continue
            if rec.org_id in seen_orgs:
                continue
            seen_orgs.add(rec.org_id)
            gross += rec.gross_revenue

        commission = (gross * partner.commission_rate).quantize(Decimal("0.01"))
        summary = PartnerCommissionSummary(
            partner_id=partner.id,
            period=period,
            gross_revenue=gross.quantize(Decimal("0.01")),
            commission_amount=commission,
            org_count=len(seen_orgs),
        )
        self._snapshots[key] = summary
        return summary

    def get_snapshot(
        self, partner_id: str, period: str
    ) -> PartnerCommissionSummary | None:
        """Return the last computed idempotent snapshot for `(partner_id, period)`."""
        return self._snapshots.get((partner_id, period))


__all__ = ["OrgUsageRecord", "PartnerCommissionSummary", "PartnerWorker"]
