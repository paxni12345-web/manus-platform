"""Unit tests for sandbox resource limit clamping and provider flag mapping.

Targets: packages/sandbox/resource_limits.py (Docker/Fly/E2B conversions and bounds).
Invariants: Clamps extreme specs to ceilings and raises strictly when clamp=False.
"""

from __future__ import annotations

import pytest

from packages.contracts.sandbox import ExecRequest, ResourceLimits
from packages.sandbox.resource_limits import (
    DEFAULT_CEILINGS,
    ResourceCeilings,
    bound_exec_request,
    resolve_resource_limits,
    to_docker_flags,
    to_e2b_flags,
    to_fly_flags,
    to_provider_flags,
)

pytestmark = pytest.mark.unit


def test_resolve_clamps_high_and_low_values_to_ceilings() -> None:
    """Custom limits above/below ceilings are clamped to safe bounds."""
    cap = ResourceCeilings(
        min_cpu_cores=0.5,
        max_cpu_cores=2.0,
        min_memory_mb=128,
        max_memory_mb=1024,
        min_disk_mb=256,
        max_disk_mb=2048,
        min_pids_limit=32,
        max_pids_limit=256,
        min_cmd_timeout_s=5,
        max_cmd_timeout_s=90,
    )
    high = ResourceLimits(
        cpu_cores=8.0, memory_mb=8192, disk_mb=16_384, pids_limit=512, cmd_timeout_s=300
    )
    clamped_high = resolve_resource_limits(high, ceilings=cap)
    assert clamped_high == ResourceLimits(
        cpu_cores=2.0, memory_mb=1024, disk_mb=2048, pids_limit=256, cmd_timeout_s=90
    )

    low = ResourceLimits(
        cpu_cores=0.1, memory_mb=64, disk_mb=64, pids_limit=8, cmd_timeout_s=1
    )
    clamped_low = resolve_resource_limits(low, ceilings=cap)
    assert clamped_low == ResourceLimits(
        cpu_cores=0.5, memory_mb=128, disk_mb=256, pids_limit=32, cmd_timeout_s=5
    )


@pytest.mark.parametrize(
    "bad_limits",
    [
        ResourceLimits(cpu_cores=16.0),
        ResourceLimits(memory_mb=32_768),
        ResourceLimits(disk_mb=65_536),
        ResourceLimits(pids_limit=4096),
        ResourceLimits(cmd_timeout_s=999),
    ],
)
def test_resolve_raises_when_clamp_false(bad_limits: ResourceLimits) -> None:
    """Setting clamp=False rejects any resource dimension exceeding DEFAULT_CEILINGS."""
    with pytest.raises(ValueError, match="exceeds allowed bounds"):
        resolve_resource_limits(bad_limits, ceilings=DEFAULT_CEILINGS, clamp=False)


def test_to_docker_flags_sets_cgroups_and_hardened_tmpfs() -> None:
    """Docker flags set nano_cpus, memory/memswap equality, pids, and noexec /tmp."""
    flags = to_docker_flags(
        ResourceLimits(cpu_cores=1.5, memory_mb=768, disk_mb=2048, pids_limit=96),
        tmp_size_mb=256,
    )
    assert flags.nano_cpus == 1_500_000_000
    assert flags.mem_limit == "768m"
    assert flags.memswap_limit == "768m"
    assert flags.pids_limit == 96
    assert flags.cpu_period_us == 100_000
    assert flags.cpu_quota_us == 150_000
    assert "noexec" in flags.tmpfs["/tmp"]
    assert "size=256m" in flags.tmpfs["/tmp"]
    assert flags.tmpfs["/workspace"] == "rw,nosuid,nodev,size=2048m"


def test_fly_and_e2b_and_generic_provider_flags() -> None:
    """Fly, E2B, and generic to_provider_flags honor minimums and rounding."""
    lim = ResourceLimits(cpu_cores=0.5, memory_mb=128, disk_mb=1500, cmd_timeout_s=45)
    fly = to_fly_flags(lim)
    assert fly.cpus == 1
    assert fly.cpu_kind == "shared"
    assert fly.memory_mb == 256
    assert fly.disk_gb == 2

    e2b = to_e2b_flags(lim)
    assert e2b.cpu_count == 1
    assert e2b.memory_mb == 512
    assert e2b.disk_mb == 1500
    assert e2b.timeout_s == 45

    assert to_provider_flags("DOCKER", lim)["mem_limit"] == "128m"
    assert to_provider_flags("fly", lim)["disk_gb"] == 2
    assert to_provider_flags("e2b", lim)["timeout_s"] == 45
    assert to_provider_flags("fake", lim)["memory_mb"] == 128

    with pytest.raises(ValueError, match="Unsupported sandbox provider"):
        to_provider_flags("unknown", lim)


def test_bound_exec_request_clamps_timeout() -> None:
    """bound_exec_request reduces excessive ExecRequest timeout to cmd_timeout_s."""
    limits = ResourceLimits(cmd_timeout_s=30)
    req_over = ExecRequest(command="sleep 10", timeout_s=120)
    bounded = bound_exec_request(req_over, limits)
    assert bounded.timeout_s == 30
    assert bounded.command == "sleep 10"

    req_ok = ExecRequest(command="echo hi", timeout_s=15)
    assert bound_exec_request(req_ok, limits) is req_ok
