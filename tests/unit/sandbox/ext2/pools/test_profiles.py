"""Tests for workload-based pool profile selection."""

from __future__ import annotations

from packages.sandbox.ext2.pools.profiles import WorkloadType, select_profile


def test_select_profile_by_workload_and_constraints() -> None:
    small = select_profile(WorkloadType.lightweight)
    assert small.tier == "small"

    gpu = select_profile(WorkloadType.ml_gpu, requires_gpu=True)
    assert gpu.tier == "gpu"
    assert gpu.gpu_count >= 1

    bumped = select_profile(WorkloadType.lightweight, min_memory_mb=8192)
    assert bumped.memory_mb >= 8192
