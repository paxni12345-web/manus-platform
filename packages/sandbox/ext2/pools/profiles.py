"""Predefined sandbox resource profiles and workload-based profile selection."""

from __future__ import annotations

from enum import StrEnum

from packages.contracts.sandbox_ext2 import PoolProfile


class WorkloadType(StrEnum):
    """High-level task workload categories mapped to pool profiles."""

    lightweight = "lightweight"
    general = "general"
    heavy_build = "heavy_build"
    ml_gpu = "ml_gpu"


DEFAULT_PROFILES: dict[str, PoolProfile] = {
    "small-py": PoolProfile(
        name="small-py",
        tier="small",
        cpu_cores=1.0,
        memory_mb=1024,
        disk_gb=10,
        gpu_count=0,
        image_variant="python_minimal",
        warm_min=2,
        warm_max=20,
    ),
    "medium-py": PoolProfile(
        name="medium-py",
        tier="medium",
        cpu_cores=2.0,
        memory_mb=4096,
        disk_gb=20,
        gpu_count=0,
        image_variant="python_data",
        warm_min=2,
        warm_max=15,
    ),
    "large-build": PoolProfile(
        name="large-build",
        tier="large",
        cpu_cores=8.0,
        memory_mb=16384,
        disk_gb=80,
        gpu_count=0,
        image_variant="fullstack_build",
        warm_min=1,
        warm_max=8,
    ),
    "gpu-a10g": PoolProfile(
        name="gpu-a10g",
        tier="gpu",
        cpu_cores=8.0,
        memory_mb=32768,
        disk_gb=100,
        gpu_count=1,
        gpu_type="NVIDIA-A10G",
        image_variant="cuda_ml",
        warm_min=1,
        warm_max=4,
    ),
}

_WORKLOAD_MAP: dict[WorkloadType, str] = {
    WorkloadType.lightweight: "small-py",
    WorkloadType.general: "medium-py",
    WorkloadType.heavy_build: "large-build",
    WorkloadType.ml_gpu: "gpu-a10g",
}


def select_profile(
    workload: WorkloadType,
    *,
    min_memory_mb: int = 0,
    requires_gpu: bool = False,
    profiles: dict[str, PoolProfile] | None = None,
) -> PoolProfile:
    """Select the best matching PoolProfile for a workload and constraints."""
    catalog = profiles or DEFAULT_PROFILES
    if requires_gpu:
        gpu_profiles = [p for p in catalog.values() if p.gpu_count > 0]
        if not gpu_profiles:
            raise ValueError("No GPU profile available")
        return max(gpu_profiles, key=lambda p: p.gpu_count)

    preferred_name = _WORKLOAD_MAP[workload]
    candidate = catalog[preferred_name]
    if candidate.memory_mb >= min_memory_mb:
        return candidate

    eligible = [
        p for p in catalog.values() if p.memory_mb >= min_memory_mb and p.gpu_count == 0
    ]
    if not eligible:
        raise ValueError(f"No profile satisfies min_memory_mb={min_memory_mb}")
    return min(eligible, key=lambda p: p.memory_mb)
