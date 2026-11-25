"""Daily Stripe reconciliation service for subscriptions and invoices.

Callers: Scheduled reconciliation worker and ops scripts.
Constraints: Reports discrepancies cleanly without mutating Stripe state.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from packages.billing.stripe.client import StripeClient


@dataclass(frozen=True, slots=True)
class LocalSubscriptionSnapshot:
    """Minimal local subscription view used for reconciliation."""

    owner: str
    stripe_subscription_id: str
    status: str
    customer_id: str


@dataclass(frozen=True, slots=True)
class ReconcileDiscrepancy:
    """Single mismatch detected between local state and Stripe."""

    owner: str
    kind: str
    local_value: str
    stripe_value: str
    detail: str = ""


@dataclass(frozen=True, slots=True)
class ReconcileReport:
    """Summary of a Stripe reconciliation run."""

    checked_subscriptions: int
    discrepancies: list[ReconcileDiscrepancy] = field(default_factory=list)

    @property
    def is_clean(self) -> bool:
        """Return True when zero discrepancies were found."""
        return len(self.discrepancies) == 0


class StripeSyncService:
    """Reconciles local subscription/invoice state against Stripe API."""

    def __init__(self, client: StripeClient) -> None:
        self.client = client

    async def reconcile_subscriptions(
        self,
        local_subs: list[LocalSubscriptionSnapshot],
        *,
        local_paid_invoice_totals: dict[str, Decimal] | None = None,
    ) -> ReconcileReport:
        """Compare local subscriptions (and optional invoice totals) with Stripe."""
        discrepancies: list[ReconcileDiscrepancy] = []
        for sub in local_subs:
            remote = await self.client.get_subscription(sub.stripe_subscription_id)
            remote_status = str(remote.get("status") or "")
            if remote_status != sub.status:
                discrepancies.append(
                    ReconcileDiscrepancy(
                        owner=sub.owner,
                        kind="subscription_status_mismatch",
                        local_value=sub.status,
                        stripe_value=remote_status,
                        detail=sub.stripe_subscription_id,
                    )
                )
            if local_paid_invoice_totals is not None:
                invs = await self.client.list_invoices(sub.customer_id)
                remote_paid = sum(
                    (
                        Decimal(int(item.get("amount_paid") or 0)) / Decimal("100")
                        for item in invs.get("data", [])
                        if item.get("status") == "paid"
                    ),
                    Decimal("0"),
                )
                local_paid = local_paid_invoice_totals.get(sub.owner, Decimal("0"))
                if remote_paid != local_paid:
                    discrepancies.append(
                        ReconcileDiscrepancy(
                            owner=sub.owner,
                            kind="invoice_total_mismatch",
                            local_value=str(local_paid),
                            stripe_value=str(remote_paid),
                            detail=sub.customer_id,
                        )
                    )
        return ReconcileReport(
            checked_subscriptions=len(local_subs),
            discrepancies=discrepancies,
        )


__all__ = [
    "LocalSubscriptionSnapshot",
    "ReconcileDiscrepancy",
    "ReconcileReport",
    "StripeSyncService",
]
