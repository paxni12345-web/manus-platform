"""Tests for sandbox resource usage metering."""

from __future__ import annotations

from packages.sandbox.ext2.accounting.usage_meter import (
    ResourceUsageSample,
    UsageMeter,
)


def test_usage_meter_matches_actual_usage_within_two_percent() -> None:
    meter = UsageMeter()
    for _ in range(10):
        meter.record_sample(
            ResourceUsageSample(
                sandbox_id="sbx-m1",
                duration_seconds=6.0,
                cpu_cores_used=2.0,
                memory_gb_used=4.0,
                disk_gb_used=10.0,
                gpu_seconds=1.5,
                network_mb=2.5,
            )
        )

    summary = meter.summarize("sbx-m1")
    expected_cpu = 120.0
    expected_mem = 240.0
    assert abs(summary.cpu_core_seconds - expected_cpu) / expected_cpu <= 0.02
    assert abs(summary.memory_gb_seconds - expected_mem) / expected_mem <= 0.02
    assert summary.gpu_seconds == 15.0
    assert summary.network_mb == 25.0
