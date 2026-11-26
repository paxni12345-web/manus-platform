"""Background worker for marketplace scans, ranking, payouts, and review anomalies.

Callers: apps.worker.main and test_marketplace_worker.
Constraints: Payouts are idempotent; failed disbursements never double-pay on retry.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from decimal import Decimal

from packages.contracts.marketplace import (
    Listing,
    PayoutStatement,
    PayoutStatus,
    Review,
    Submission,
    SubmissionStatus,
)

DisburseFn = Callable[[PayoutStatement], Awaitable[str] | str]


@dataclass(frozen=True, slots=True)
class PayoutBatchResult:
    """Summary of a scheduled creator payout sweep."""

    paid: list[PayoutStatement]
    held: list[PayoutStatement]
    failed: dict[str, str]


class MarketplaceWorker:
    """Executes periodic marketplace curation, payout, and trust & safety jobs."""

    def __init__(self, disburse_fn: DisburseFn | None = None) -> None:
        self._disburse_fn = disburse_fn
        self._paid_ids: set[str] = set()

    def scan_submission(
        self, submission: Submission, *, declared_permissions: Sequence[str] = ()
    ) -> Submission:
        """Run static manifest checks on a submission and update its scan status."""
        findings: list[str] = []
        if "shell:root" in declared_permissions:
            findings.append("Forbidden permission requested: shell:root")
        if len(submission.artifact_hash) < 32:
            findings.append("Artifact SHA-256 hash is malformed.")
        passed = len(findings) == 0
        return submission.model_copy(
            update={
                "scan_passed": passed,
                "scan_findings": tuple(findings),
                "status": (
                    SubmissionStatus.pending_review
                    if passed
                    else SubmissionStatus.scan_failed
                ),
            }
        )

    def rank_listings(self, listings: Sequence[Listing]) -> list[Listing]:
        """Rank listings by weighted rating and install count descending."""
        return sorted(
            listings,
            key=lambda item: float(item.rating_avg) * 10.0 + item.install_count,
            reverse=True,
        )

    def detect_review_anomalies(
        self, reviews: Sequence[Review], *, max_unverified_per_listing: int = 3
    ) -> list[str]:
        """Return listing IDs exhibiting anomalous bursts of unverified reviews."""
        unverified_counts: Counter[str] = Counter()
        for rev in reviews:
            if not rev.verified_install or rev.usage_events == 0:
                unverified_counts[rev.listing_id] += 1
        return [
            lid
            for lid, count in unverified_counts.items()
            if count >= max_unverified_per_listing
        ]

    async def process_payouts(
        self, statements: Sequence[PayoutStatement]
    ) -> PayoutBatchResult:
        """Disburse payouts idempotently; isolate failures without double-paying."""
        paid: list[PayoutStatement] = []
        held: list[PayoutStatement] = []
        failed: dict[str, str] = {}

        for stmt in statements:
            if stmt.status == PayoutStatus.paid or stmt.id in self._paid_ids:
                continue
            if not stmt.kyc_verified or stmt.net_amount <= Decimal(0):
                held.append(stmt.model_copy(update={"status": PayoutStatus.held}))
                continue
            if self._disburse_fn is None:
                failed[stmt.id] = "No disbursement provider configured."
                continue
            try:
                raw = self._disburse_fn(stmt)
                ref = await raw if hasattr(raw, "__await__") else raw
                self._paid_ids.add(stmt.id)
                paid.append(
                    stmt.model_copy(
                        update={"status": PayoutStatus.paid, "provider_ref": str(ref)}
                    )
                )
            except Exception as exc:  # noqa: BLE001 - isolate provider failure
                failed[stmt.id] = str(exc)
        return PayoutBatchResult(paid=paid, held=held, failed=failed)


__all__ = ["MarketplaceWorker", "PayoutBatchResult"]
