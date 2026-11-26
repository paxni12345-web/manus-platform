"""Unit tests for committed-use contracts, overage, and rollover expiration."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from packages.billing.committed_use import (
    CommittedUseContract,
    RolloverBucket,
    settle_committed_period,
)


def test_rollover_never_negative_and_expired_buckets_dropped() -> None:
    now = datetime(2026, 6, 1, tzinfo=UTC)
    contract = CommittedUseContract(
        contract_id="c-1",
        owner="org-1",
        period_minimum=Decimal("1000.00"),
        overage_rate=Decimal("1.20"),
        rollover_cap=Decimal("300.00"),
        rollover_ttl_days=30,
    )
    expired = RolloverBucket(
        amount=Decimal("200.00"), expires_at=now - timedelta(days=1)
    )
    valid = RolloverBucket(
        amount=Decimal("150.00"), expires_at=now + timedelta(days=10)
    )

    stmt = settle_committed_period(
        contract,
        actual_usage=Decimal("1200.00"),
        prior_rollovers=[expired, valid],
        period_end=now,
    )
    # 1000 covered by minimum, 150 covered by valid rollover, 50 overage * 1.20 = 60.00
    assert stmt.rollover_applied == Decimal("150.00")
    assert stmt.overage_billed == Decimal("60.00")
    assert stmt.total_billed == Decimal("1060.00")
    assert stmt.new_rollover is None


def test_unused_commitment_carries_forward_up_to_cap() -> None:
    now = datetime(2026, 6, 1, tzinfo=UTC)
    contract = CommittedUseContract(
        contract_id="c-2",
        owner="org-2",
        period_minimum=Decimal("1000.00"),
        rollover_cap=Decimal("250.00"),
        rollover_ttl_days=30,
    )
    stmt = settle_committed_period(
        contract,
        actual_usage=Decimal("400.00"),
        period_end=now,
    )
    assert stmt.total_billed == Decimal("1000.00")
    assert stmt.new_rollover is not None
    assert stmt.new_rollover.amount == Decimal("250.00")
    assert stmt.new_rollover.expires_at == now + timedelta(days=30)
