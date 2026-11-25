"""Cost-aware autoscaler for warm sandbox pools."""

from __future__ import annotations

import math
from dataclasses import dataclass
from decimal import Decimal

from packages.contracts.common import Money
from packages.contracts.sandbox_ext2 import PoolProfile


@dataclass(frozen=True, slots=True)
class AutoscalerConfig:
    """Budget and time-of-day parameters for pool autoscaling."""

    hourly_budget_usd: Money
    instance_hourly_cost_usd: Money
    peak_hours_utc: frozenset[int] = frozenset(range(7, 20))
    peak_multiplier: float = 1.5
    offpeak_multiplier: float = 1.0
    headroom_ratio: float = 0.25


@dataclass(frozen=True, slots=True)
class ScalingDecision:
    """Computed target warm pool size and hourly cost."""

    desired_size: int
    estimated_hourly_cost_usd: Money
    budget_capped: bool


def compute_desired_pool_size(
    profile: PoolProfile,
    *,
    queue_depth: int,
    active_leases: int,
    hour_utc: int,
    config: AutoscalerConfig,
) -> ScalingDecision:
    """Compute target pool size from queue depth, hour of day, and budget."""
    if queue_depth < 0 or active_leases < 0:
        raise ValueError("queue_depth and active_leases must be non-negative")
    if not 0 <= hour_utc <= 23:
        raise ValueError("hour_utc must be in 0..23")

    multiplier = (
        config.peak_multiplier
        if hour_utc in config.peak_hours_utc
        else config.offpeak_multiplier
    )
    demand = active_leases + math.ceil(queue_depth * (1.0 + config.headroom_ratio))
    raw_target = max(profile.warm_min, math.ceil(demand * multiplier))
    clamped = min(profile.warm_max, raw_target)

    if config.instance_hourly_cost_usd > Decimal("0"):
        max_by_budget = int(config.hourly_budget_usd // config.instance_hourly_cost_usd)
    else:
        max_by_budget = profile.warm_max

    budget_capped = clamped > max_by_budget
    desired = min(clamped, max_by_budget)
    desired = max(0, desired)
    cost = config.instance_hourly_cost_usd * desired
    return ScalingDecision(
        desired_size=desired,
        estimated_hourly_cost_usd=cost,
        budget_capped=budget_capped,
    )
