"""Privacy-preserving usage rollup across partner customer sub-organizations."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal


@dataclass(frozen=True)
class OrgUsageRecord:
    """Numeric usage event for a customer org (intentionally contains no content)."""

    partner_id: str
    sub_org_id: str
    period: str
    tasks_run: int
    tokens_used: int
    compute_credits: Decimal


@dataclass(frozen=True)
class PartnerUsageRollup:
    """Aggregated partner-level usage report without customer prompt/file content."""

    partner_id: str
    period: str
    active_sub_orgs: int
    total_tasks_run: int
    total_tokens_used: int
    total_compute_credits: Decimal


@dataclass
class UsageRollupService:
    """Collects numeric sub-org usage and produces content-free partner rollups."""

    _records: list[OrgUsageRecord] = field(default_factory=list)

    def record_usage(self, record: OrgUsageRecord) -> None:
        """Record a numeric usage entry for a partner's sub-org."""
        if record.tasks_run < 0 or record.tokens_used < 0:
            raise ValueError("Usage counters must be non-negative")
        self._records.append(record)

    def rollup_for_partner(self, *, partner_id: str, period: str) -> PartnerUsageRollup:
        """Aggregate numeric usage for a partner in a billing period."""
        matching = [
            r
            for r in self._records
            if r.partner_id == partner_id and r.period == period
        ]
        org_ids = {r.sub_org_id for r in matching}
        return PartnerUsageRollup(
            partner_id=partner_id,
            period=period,
            active_sub_orgs=len(org_ids),
            total_tasks_run=sum(r.tasks_run for r in matching),
            total_tokens_used=sum(r.tokens_used for r in matching),
            total_compute_credits=sum(
                (r.compute_credits for r in matching), Decimal("0.00")
            ),
        )
