"""Unit tests for MarketplaceWorker: failed payouts never double-pay on retry."""

from __future__ import annotations

from decimal import Decimal

import pytest

from apps.worker.marketplace_worker import MarketplaceWorker
from packages.contracts.marketplace import (
    PayoutStatement,
    PayoutStatus,
    Review,
    Submission,
    SubmissionStatus,
)


@pytest.mark.asyncio
async def test_marketplace_worker_payout_idempotency_and_failure_isolation() -> None:
    """Failed payouts retry safely; already-paid payouts never double-pay."""
    calls: list[str] = []
    fail_once = True

    def disburse(stmt: PayoutStatement) -> str:
        nonlocal fail_once
        calls.append(stmt.id)
        if stmt.id == "pay-1" and fail_once:
            fail_once = False
            raise RuntimeError("Stripe transient timeout")
        return f"tr_{stmt.id}"

    p1 = PayoutStatement(
        id="pay-1",
        creator_id="c-1",
        period="2026-11",
        gross_amount=Decimal("100.00"),
        platform_fee=Decimal("15.00"),
        net_amount=Decimal("85.00"),
        kyc_verified=True,
    )
    p2 = PayoutStatement(
        id="pay-2",
        creator_id="c-2",
        period="2026-11",
        gross_amount=Decimal("50.00"),
        platform_fee=Decimal("7.50"),
        net_amount=Decimal("42.50"),
        kyc_verified=True,
    )

    worker = MarketplaceWorker(disburse_fn=disburse)
    first = await worker.process_payouts([p1, p2])
    assert "pay-1" in first.failed
    assert [p.id for p in first.paid] == ["pay-2"]
    assert first.paid[0].status == PayoutStatus.paid

    # Retry with both: pay-2 must NOT be disbursed again; pay-1 succeeds once.
    second = await worker.process_payouts([p1, *first.paid])
    assert [p.id for p in second.paid] == ["pay-1"]
    assert second.failed == {}
    assert calls == ["pay-1", "pay-2", "pay-1"]


def test_marketplace_worker_scan_and_anomaly_detection() -> None:
    """Scan flags forbidden permissions and anomaly detector flags unverified bursts."""
    worker = MarketplaceWorker()
    sub = Submission(
        listing_id="lst-1",
        submitter_id="c-1",
        version="1.0.0",
        artifact_hash="a" * 32,
    )
    bad = worker.scan_submission(sub, declared_permissions=["shell:root"])
    assert bad.status == SubmissionStatus.scan_failed
    assert not bad.scan_passed

    reviews = [
        Review(listing_id="lst-1", author_id=f"u-{i}", rating=5, verified_install=False)
        for i in range(3)
    ]
    assert worker.detect_review_anomalies(reviews) == ["lst-1"]
