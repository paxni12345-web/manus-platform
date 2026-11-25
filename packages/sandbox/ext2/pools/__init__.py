"""Warm sandbox pool, autoscaling, profiles, placement, GPU scheduling, and health."""

from __future__ import annotations

from packages.sandbox.ext2.pools.autoscaler import (
    AutoscalerConfig,
    ScalingDecision,
    compute_desired_pool_size,
)
from packages.sandbox.ext2.pools.gpu_scheduler import GpuJob, GpuScheduler, GpuSlot
from packages.sandbox.ext2.pools.health import HealthProbeResult, PoolHealthMonitor
from packages.sandbox.ext2.pools.placement import (
    NodeCandidate,
    PlacementError,
    select_placement,
)
from packages.sandbox.ext2.pools.profiles import (
    DEFAULT_PROFILES,
    WorkloadType,
    select_profile,
)
from packages.sandbox.ext2.pools.reaper import OrphanResource, PoolReaper
from packages.sandbox.ext2.pools.warm_pool import (
    WarmInstance,
    WarmPool,
    WarmPoolExhaustedError,
)

__all__ = [
    "AutoscalerConfig",
    "DEFAULT_PROFILES",
    "GpuJob",
    "GpuScheduler",
    "GpuSlot",
    "HealthProbeResult",
    "NodeCandidate",
    "OrphanResource",
    "PlacementError",
    "PoolHealthMonitor",
    "PoolReaper",
    "ScalingDecision",
    "WarmInstance",
    "WarmPool",
    "WarmPoolExhaustedError",
    "WorkloadType",
    "compute_desired_pool_size",
    "select_placement",
    "select_profile",
]
