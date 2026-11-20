"""Tool-server /health and /metrics telemetry endpoint and FastAPI router factory.

Callers: Toolserver app assembly and sandbox readiness health probes.
Constraints: Pure stdlib + contracts; uses lazy FastAPI import; zero db/secrets imports.
"""

from __future__ import annotations

import importlib
import os
import shutil
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from packages.contracts.sandbox import ResourceLimits

_PROCESS_START_MONOTONIC = time.monotonic()


@dataclass(frozen=True, slots=True)
class SandboxMetrics:
    """Point-in-time CPU, memory, disk, and uptime telemetry for a sandbox."""

    status: str
    uptime_s: float
    workspace_exists: bool
    memory_used_mb: float
    memory_total_mb: float
    disk_free_mb: float
    load_avg_1m: float
    default_limits: dict[str, int | float]


def _read_linux_memory_mb() -> tuple[float, float]:
    meminfo = Path("/proc/meminfo")
    if not meminfo.is_file():
        return 0.0, 0.0
    total_kb = 0
    avail_kb = 0
    for line in meminfo.read_text(encoding="utf-8").splitlines():
        if line.startswith("MemTotal:"):
            total_kb = int(line.split()[1])
        elif line.startswith("MemAvailable:"):
            avail_kb = int(line.split()[1])
    total_mb = round(total_kb / 1024.0, 2)
    used_mb = round(max(0, total_kb - avail_kb) / 1024.0, 2)
    return used_mb, total_mb


def read_sandbox_metrics(workspace_root: Path = Path("/workspace")) -> SandboxMetrics:
    """Collect sandbox uptime, memory, disk, and 1-minute load average metrics."""
    used_mb, total_mb = _read_linux_memory_mb()
    usage_target = workspace_root if workspace_root.exists() else Path("/")
    disk_free_mb = round(shutil.disk_usage(usage_target).free / (1024.0 * 1024.0), 2)
    try:
        load_1m = round(os.getloadavg()[0], 3)
    except OSError:
        load_1m = 0.0
    return SandboxMetrics(
        status="ok",
        uptime_s=round(max(0.0, time.monotonic() - _PROCESS_START_MONOTONIC), 3),
        workspace_exists=workspace_root.is_dir(),
        memory_used_mb=used_mb,
        memory_total_mb=total_mb,
        disk_free_mb=disk_free_mb,
        load_avg_1m=load_1m,
        default_limits=ResourceLimits().model_dump(),
    )


def get_health_payload(workspace_root: Path = Path("/workspace")) -> dict[str, Any]:
    """Return lightweight readiness payload suitable for Docker/K8s healthchecks."""
    return {
        "status": "ok",
        "workspace_exists": workspace_root.is_dir(),
        "uptime_s": round(max(0.0, time.monotonic() - _PROCESS_START_MONOTONIC), 3),
    }


def get_metrics_payload(workspace_root: Path = Path("/workspace")) -> dict[str, Any]:
    """Return serialized sandbox resource metrics dictionary."""
    m = read_sandbox_metrics(workspace_root)
    return {
        "status": m.status,
        "uptime_s": m.uptime_s,
        "workspace_exists": m.workspace_exists,
        "memory_used_mb": m.memory_used_mb,
        "memory_total_mb": m.memory_total_mb,
        "disk_free_mb": m.disk_free_mb,
        "load_avg_1m": m.load_avg_1m,
        "default_limits": m.default_limits,
    }


def build_health_router(workspace_root: Path = Path("/workspace")) -> Any:
    """Build a FastAPI APIRouter exposing GET /health and GET /metrics."""
    fastapi = importlib.import_module("fastapi")
    router: Any = fastapi.APIRouter(tags=["health"])

    async def health_endpoint() -> dict[str, Any]:
        return get_health_payload(workspace_root)

    async def metrics_endpoint() -> dict[str, Any]:
        return get_metrics_payload(workspace_root)

    router.add_api_route("/health", health_endpoint, methods=["GET"])
    router.add_api_route("/healthz", health_endpoint, methods=["GET"])
    router.add_api_route("/metrics", metrics_endpoint, methods=["GET"])
    return router


__all__ = [
    "SandboxMetrics",
    "build_health_router",
    "get_health_payload",
    "get_metrics_payload",
    "read_sandbox_metrics",
]
