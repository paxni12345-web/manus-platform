"""Public dependency health status aggregator (db, redis, s3, llm, sandbox).

Callers: API status_service and /v1/status router.
Constraints: Never exposes internal hostnames, credentials, or stack traces.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from typing import Literal

HealthLevel = Literal["operational", "degraded", "outage"]
ProbeFn = Callable[[], Awaitable[bool]]


@dataclass(frozen=True, slots=True)
class DependencyStatus:
    """Sanitized public health state for a single platform dependency."""

    name: str
    status: HealthLevel


@dataclass(frozen=True, slots=True)
class PlatformStatusReport:
    """Aggregated public status report."""

    overall: HealthLevel
    dependencies: list[DependencyStatus]


async def aggregate_status(probes: Mapping[str, ProbeFn]) -> PlatformStatusReport:
    """Run dependency probes and return sanitized operational/degraded/outage."""
    deps: list[DependencyStatus] = []
    unhealthy = 0
    for name in sorted(probes):
        try:
            ok = await probes[name]()
        except Exception:
            ok = False
        if not ok:
            unhealthy += 1
        deps.append(
            DependencyStatus(
                name=name,
                status="operational" if ok else "outage",
            )
        )

    if unhealthy == 0:
        overall: HealthLevel = "operational"
    elif unhealthy == len(deps) and deps:
        overall = "outage"
    else:
        overall = "degraded"
    return PlatformStatusReport(overall=overall, dependencies=deps)


__all__ = [
    "DependencyStatus",
    "HealthLevel",
    "PlatformStatusReport",
    "ProbeFn",
    "aggregate_status",
]
