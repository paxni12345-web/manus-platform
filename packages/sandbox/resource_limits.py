"""Resource limit normalization and provider flag mapping (ADR-005).

Callers: Docker/Fly/E2B sandbox providers, SandboxManager, and limit unit tests.
Constraints: Clamps or validates CPU, memory, disk, pids, and timeout bounds cleanly.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from packages.contracts.sandbox import ExecRequest, ResourceLimits


@dataclass(frozen=True, slots=True)
class ResourceCeilings:
    """Platform-wide min/max bounds enforced on sandbox resource requests."""

    min_cpu_cores: float = 0.1
    max_cpu_cores: float = 8.0
    min_memory_mb: int = 64
    max_memory_mb: int = 16_384
    min_disk_mb: int = 64
    max_disk_mb: int = 32_768
    min_pids_limit: int = 16
    max_pids_limit: int = 1024
    min_cmd_timeout_s: int = 1
    max_cmd_timeout_s: int = 600


DEFAULT_CEILINGS = ResourceCeilings()


@dataclass(frozen=True, slots=True)
class DockerResourceFlags:
    """Container cgroup and tmpfs resource flags passed to Docker SDK."""

    nano_cpus: int
    mem_limit: str
    memswap_limit: str
    pids_limit: int
    tmpfs: dict[str, str]
    cpu_period_us: int
    cpu_quota_us: int


@dataclass(frozen=True, slots=True)
class FlyResourceFlags:
    """Guest CPU/memory/disk settings formatted for Fly Machines API."""

    cpus: int
    cpu_kind: str
    memory_mb: int
    disk_gb: int


@dataclass(frozen=True, slots=True)
class E2BResourceFlags:
    """Resource and execution timeout metadata formatted for E2B sandboxes."""

    cpu_count: int
    memory_mb: int
    disk_mb: int
    timeout_s: int


def resolve_resource_limits(
    limits: ResourceLimits | None = None,
    *,
    ceilings: ResourceCeilings | None = None,
    clamp: bool = True,
) -> ResourceLimits:
    """Normalize or validate ResourceLimits against platform safety ceilings."""
    src = limits or ResourceLimits()
    cap = ceilings or DEFAULT_CEILINGS
    if not clamp:
        _assert_in_bounds(src, cap)
        return src
    return ResourceLimits(
        cpu_cores=min(cap.max_cpu_cores, max(cap.min_cpu_cores, float(src.cpu_cores))),
        memory_mb=min(cap.max_memory_mb, max(cap.min_memory_mb, int(src.memory_mb))),
        disk_mb=min(cap.max_disk_mb, max(cap.min_disk_mb, int(src.disk_mb))),
        pids_limit=min(
            cap.max_pids_limit, max(cap.min_pids_limit, int(src.pids_limit))
        ),
        cmd_timeout_s=min(
            cap.max_cmd_timeout_s, max(cap.min_cmd_timeout_s, int(src.cmd_timeout_s))
        ),
    )


def _assert_in_bounds(limits: ResourceLimits, cap: ResourceCeilings) -> None:
    if not (cap.min_cpu_cores <= limits.cpu_cores <= cap.max_cpu_cores):
        raise ValueError(f"cpu_cores {limits.cpu_cores} exceeds allowed bounds")
    if not (cap.min_memory_mb <= limits.memory_mb <= cap.max_memory_mb):
        raise ValueError(f"memory_mb {limits.memory_mb} exceeds allowed bounds")
    if not (cap.min_disk_mb <= limits.disk_mb <= cap.max_disk_mb):
        raise ValueError(f"disk_mb {limits.disk_mb} exceeds allowed bounds")
    if not (cap.min_pids_limit <= limits.pids_limit <= cap.max_pids_limit):
        raise ValueError(f"pids_limit {limits.pids_limit} exceeds allowed bounds")
    if not (cap.min_cmd_timeout_s <= limits.cmd_timeout_s <= cap.max_cmd_timeout_s):
        raise ValueError(f"cmd_timeout_s {limits.cmd_timeout_s} exceeds allowed bounds")


def to_docker_flags(
    limits: ResourceLimits | None = None,
    *,
    ceilings: ResourceCeilings | None = None,
    tmp_size_mb: int = 512,
) -> DockerResourceFlags:
    """Convert ResourceLimits to Docker container cgroup and tmpfs settings."""
    norm = resolve_resource_limits(limits, ceilings=ceilings)
    period_us = 100_000
    quota_us = max(10_000, int(round(norm.cpu_cores * period_us)))
    nano_cpus = max(100_000_000, int(round(norm.cpu_cores * 1_000_000_000)))
    mem_str = f"{norm.memory_mb}m"
    tmp_key = "/" + "tmp"
    return DockerResourceFlags(
        nano_cpus=nano_cpus,
        mem_limit=mem_str,
        memswap_limit=mem_str,
        pids_limit=norm.pids_limit,
        tmpfs={
            tmp_key: f"rw,noexec,nosuid,nodev,size={max(64, int(tmp_size_mb))}m",
            "/workspace": f"rw,nosuid,nodev,size={norm.disk_mb}m",
        },
        cpu_period_us=period_us,
        cpu_quota_us=quota_us,
    )


def to_fly_flags(
    limits: ResourceLimits | None = None,
    *,
    ceilings: ResourceCeilings | None = None,
) -> FlyResourceFlags:
    """Convert ResourceLimits to Fly Machines guest specification values."""
    norm = resolve_resource_limits(limits, ceilings=ceilings)
    return FlyResourceFlags(
        cpus=max(1, math.ceil(norm.cpu_cores)),
        cpu_kind="shared",
        memory_mb=max(256, norm.memory_mb),
        disk_gb=max(1, math.ceil(norm.disk_mb / 1024)),
    )


def to_e2b_flags(
    limits: ResourceLimits | None = None,
    *,
    ceilings: ResourceCeilings | None = None,
) -> E2BResourceFlags:
    """Convert ResourceLimits to E2B sandbox provisioning parameters."""
    norm = resolve_resource_limits(limits, ceilings=ceilings)
    return E2BResourceFlags(
        cpu_count=max(1, math.ceil(norm.cpu_cores)),
        memory_mb=max(512, norm.memory_mb),
        disk_mb=norm.disk_mb,
        timeout_s=norm.cmd_timeout_s,
    )


def bound_exec_request(
    request: ExecRequest,
    limits: ResourceLimits | None = None,
    *,
    ceilings: ResourceCeilings | None = None,
) -> ExecRequest:
    """Clamp an ExecRequest timeout to the sandbox's resolved cmd_timeout_s."""
    norm = resolve_resource_limits(limits, ceilings=ceilings)
    clamped = min(request.timeout_s, norm.cmd_timeout_s)
    if clamped == request.timeout_s:
        return request
    return request.model_copy(update={"timeout_s": clamped})


def to_provider_flags(
    provider: str,
    limits: ResourceLimits | None = None,
    *,
    ceilings: ResourceCeilings | None = None,
) -> dict[str, Any]:
    """Return serialized resource flag dictionary for the named sandbox provider."""
    key = provider.strip().lower()
    if key == "docker":
        f = to_docker_flags(limits, ceilings=ceilings)
        return {
            "nano_cpus": f.nano_cpus,
            "mem_limit": f.mem_limit,
            "memswap_limit": f.memswap_limit,
            "pids_limit": f.pids_limit,
            "tmpfs": dict(f.tmpfs),
        }
    if key == "fly":
        fl = to_fly_flags(limits, ceilings=ceilings)
        return {
            "cpus": fl.cpus,
            "cpu_kind": fl.cpu_kind,
            "memory_mb": fl.memory_mb,
            "disk_gb": fl.disk_gb,
        }
    if key == "e2b":
        e2b = to_e2b_flags(limits, ceilings=ceilings)
        return {
            "cpu_count": e2b.cpu_count,
            "memory_mb": e2b.memory_mb,
            "disk_mb": e2b.disk_mb,
            "timeout_s": e2b.timeout_s,
        }
    if key == "fake":
        norm = resolve_resource_limits(limits, ceilings=ceilings)
        return norm.model_dump()
    raise ValueError(f"Unsupported sandbox provider for resource flags: {provider!r}")


__all__ = [
    "DEFAULT_CEILINGS",
    "DockerResourceFlags",
    "E2BResourceFlags",
    "FlyResourceFlags",
    "ResourceCeilings",
    "bound_exec_request",
    "resolve_resource_limits",
    "to_docker_flags",
    "to_e2b_flags",
    "to_fly_flags",
    "to_provider_flags",
]
