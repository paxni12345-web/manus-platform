"""Per-sandbox CPU, RAM, disk, GPU, and network usage metering."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ResourceUsageSample:
    """Single interval sample of sandbox resource consumption."""

    sandbox_id: str
    duration_seconds: float
    cpu_cores_used: float
    memory_gb_used: float
    disk_gb_used: float
    gpu_seconds: float = 0.0
    network_mb: float = 0.0


@dataclass(frozen=True, slots=True)
class UsageSummary:
    """Aggregated resource usage totals ready for billing ingestion."""

    sandbox_id: str
    cpu_core_seconds: float
    memory_gb_seconds: float
    disk_gb_seconds: float
    gpu_seconds: float
    network_mb: float


class UsageMeter:
    """Accumulate resource usage samples per sandbox with high precision."""

    def __init__(self) -> None:
        self._samples: dict[str, list[ResourceUsageSample]] = {}

    def record_sample(self, sample: ResourceUsageSample) -> None:
        """Record a resource consumption sample for a sandbox."""
        if sample.duration_seconds < 0:
            raise ValueError("duration_seconds must be non-negative")
        self._samples.setdefault(sample.sandbox_id, []).append(sample)

    def summarize(self, sandbox_id: str) -> UsageSummary:
        """Compute total CPU, RAM, disk, GPU, and network usage for a sandbox."""
        samples = self._samples.get(sandbox_id, ())
        cpu_core_seconds = sum(s.cpu_cores_used * s.duration_seconds for s in samples)
        memory_gb_seconds = sum(s.memory_gb_used * s.duration_seconds for s in samples)
        disk_gb_seconds = sum(s.disk_gb_used * s.duration_seconds for s in samples)
        gpu_seconds = sum(s.gpu_seconds for s in samples)
        network_mb = sum(s.network_mb for s in samples)
        return UsageSummary(
            sandbox_id=sandbox_id,
            cpu_core_seconds=cpu_core_seconds,
            memory_gb_seconds=memory_gb_seconds,
            disk_gb_seconds=disk_gb_seconds,
            gpu_seconds=gpu_seconds,
            network_mb=network_mb,
        )
