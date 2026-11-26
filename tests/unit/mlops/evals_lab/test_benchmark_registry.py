"""Unit tests for BenchmarkRegistry version locking."""

from __future__ import annotations

import pytest

from packages.mlops.evals_lab.benchmark_registry import (
    BenchmarkEntry,
    BenchmarkRegistry,
    BenchmarkSource,
)


@pytest.mark.unit
def test_benchmark_registry_version_can_be_locked() -> None:
    registry = BenchmarkRegistry()
    entry = BenchmarkEntry(
        name="swe_bench_lite",
        version="1.0.0",
        source=BenchmarkSource.public,
        license_spdx="MIT",
        dataset_ref="hf://princeton-nlp/SWE-bench_Lite@v1.0.0",
    )
    registry.register(entry)
    locked = registry.lock_version("swe_bench_lite", "1.0.0")
    assert locked.locked is True
    assert registry.get("swe_bench_lite", "1.0.0").locked is True

    with pytest.raises(ValueError, match="locked"):
        registry.register(entry)
