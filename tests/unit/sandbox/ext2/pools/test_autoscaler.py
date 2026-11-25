"""Tests for budget-bounded pool autoscaler."""

from __future__ import annotations

from decimal import Decimal

from packages.contracts.sandbox_ext2 import PoolProfile
from packages.sandbox.ext2.pools.autoscaler import (
    AutoscalerConfig,
    compute_desired_pool_size,
)


def test_autoscaler_never_exceeds_budget_and_scales_on_spike() -> None:
    profile = PoolProfile(name="med", warm_min=2, warm_max=20)
    cfg = AutoscalerConfig(
        hourly_budget_usd=Decimal("5.00"),
        instance_hourly_cost_usd=Decimal("0.50"),
    )

    spike = compute_desired_pool_size(
        profile,
        queue_depth=30,
        active_leases=5,
        hour_utc=12,
        config=cfg,
    )
    assert spike.budget_capped is True
    assert spike.desired_size == 10
    assert spike.estimated_hourly_cost_usd <= cfg.hourly_budget_usd

    normal = compute_desired_pool_size(
        profile,
        queue_depth=4,
        active_leases=2,
        hour_utc=2,
        config=cfg,
    )
    assert normal.budget_capped is False
    assert normal.desired_size >= 6
