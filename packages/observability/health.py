"""Dependency readiness check registry returning status and per-check latency_ms.

Callers: packages/observability/__init__.py, apps/api health/readiness endpoints.
Constraints: Imports logging/stdlib only (no DB deps); scrubs secrets; < 250 LOC.
"""

from __future__ import annotations

import asyncio
import inspect
import time
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from typing import Any, Literal

from packages.observability.logging import redact_text_secrets

CheckReturn = bool | Mapping[str, Any]
CheckFn = Callable[[], CheckReturn | Awaitable[CheckReturn]]


@dataclass(frozen=True, slots=True)
class _RegisteredCheck:
    name: str
    fn: CheckFn
    critical: bool = True
    timeout_s: float = 2.0


@dataclass(frozen=True, slots=True)
class CheckResult:
    """Outcome and measured latency of a single dependency health probe."""

    name: str
    healthy: bool
    critical: bool
    latency_ms: float
    status: Literal["ok", "error"]
    error: str | None = None
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Serialize check outcome for JSON readiness responses."""
        out: dict[str, Any] = {
            "status": self.status,
            "healthy": self.healthy,
            "critical": self.critical,
            "latency_ms": self.latency_ms,
        }
        if self.error is not None:
            out["error"] = self.error
        if self.details:
            out["details"] = dict(self.details)
        return out


@dataclass(frozen=True, slots=True)
class ReadinessReport:
    """Aggregated readiness report across all registered dependency checks."""

    status: Literal["ready", "degraded", "unavailable"]
    ready: bool
    checks: dict[str, CheckResult]
    total_latency_ms: float

    def to_dict(self) -> dict[str, Any]:
        """Serialize report into HTTP `/readyz` response JSON."""
        return {
            "status": self.status,
            "ready": self.ready,
            "total_latency_ms": self.total_latency_ms,
            "checks": {k: v.to_dict() for k, v in self.checks.items()},
        }


class ReadinessCheckRegistry:
    """Registry managing async/sync dependency probes for `/healthz` and `/readyz`."""

    def __init__(self, *, default_timeout_s: float = 2.0) -> None:
        self._default_timeout_s = default_timeout_s
        self._checks: dict[str, _RegisteredCheck] = {}

    def register(
        self,
        name: str,
        check: CheckFn,
        *,
        critical: bool = True,
        timeout_s: float | None = None,
    ) -> None:
        """Register a named async or sync probe function."""
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("Check name must be non-empty")
        timeout = self._default_timeout_s if timeout_s is None else float(timeout_s)
        if timeout <= 0:
            raise ValueError("timeout_s must be positive")
        self._checks[clean_name] = _RegisteredCheck(
            name=clean_name, fn=check, critical=critical, timeout_s=timeout
        )

    def unregister(self, name: str) -> None:
        """Remove a previously registered check by name."""
        self._checks.pop(name, None)

    def list_checks(self) -> list[str]:
        """Return registered check names in insertion order."""
        return list(self._checks)

    async def run_check(self, name: str) -> CheckResult:
        """Execute one named check with timeout protection and latency measurement."""
        entry = self._checks[name]
        started = time.perf_counter()
        healthy = False
        err_msg: str | None = None
        details: dict[str, Any] = {}
        try:
            raw = entry.fn()
            outcome = (
                await asyncio.wait_for(raw, timeout=entry.timeout_s)
                if inspect.isawaitable(raw)
                else raw
            )
            if isinstance(outcome, Mapping):
                details = dict(outcome)
                healthy = bool(outcome.get("ok", outcome.get("healthy", True)))
                if not healthy:
                    err_msg = str(outcome.get("error") or "check failed")
            else:
                healthy = bool(outcome)
                if not healthy:
                    err_msg = "check returned False"
        except TimeoutError:
            err_msg = f"timed out after {entry.timeout_s:.2f}s"
        except Exception as exc:
            err_msg = redact_text_secrets(f"{type(exc).__name__}: {exc}")
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return CheckResult(
            name=entry.name,
            healthy=healthy,
            critical=entry.critical,
            latency_ms=latency_ms,
            status="ok" if healthy else "error",
            error=err_msg,
            details=details,
        )

    async def check_all(self, *, parallel: bool = True) -> ReadinessReport:
        """Run all registered checks and aggregate into a `ReadinessReport`."""
        started = time.perf_counter()
        names = list(self._checks)
        if not names:
            return ReadinessReport(
                status="ready", ready=True, checks={}, total_latency_ms=0.0
            )
        if parallel:
            results = await asyncio.gather(*(self.run_check(n) for n in names))
        else:
            results = [await self.run_check(n) for n in names]
        mapped = {r.name: r for r in results}
        has_critical_failure = any(r.critical and not r.healthy for r in results)
        has_any_failure = any(not r.healthy for r in results)
        status: Literal["ready", "degraded", "unavailable"]
        if has_critical_failure:
            status = "unavailable"
        elif has_any_failure:
            status = "degraded"
        else:
            status = "ready"
        total_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return ReadinessReport(
            status=status,
            ready=not has_critical_failure,
            checks=mapped,
            total_latency_ms=total_ms,
        )


ReadinessRegistry = ReadinessCheckRegistry

__all__ = (
    "CheckFn",
    "CheckResult",
    "ReadinessCheckRegistry",
    "ReadinessReport",
    "ReadinessRegistry",
)
