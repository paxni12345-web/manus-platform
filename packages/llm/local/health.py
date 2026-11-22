"""Health checker for local Ollama/vLLM servers with automatic fallback selection.

Callers: Local router, model manager, and unit tests.
Constraints: Uses httpx.AsyncClient offline-testable via respx; never raises on probe.
"""

from __future__ import annotations

import time
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum

import httpx


class LocalBackend(StrEnum):
    """Supported local inference server backends."""

    ollama = "ollama"
    vllm = "vllm"


@dataclass(frozen=True, slots=True)
class LocalEndpoint:
    """Endpoint descriptor for a local or fallback inference server."""

    name: str
    base_url: str
    backend: LocalBackend = LocalBackend.ollama
    health_path: str | None = None

    def effective_health_url(self) -> str:
        """Return full URL used to probe server health."""
        path = self.health_path
        if path is None:
            path = "/api/tags" if self.backend == LocalBackend.ollama else "/health"
        return f"{self.base_url.rstrip('/')}{path}"


@dataclass(frozen=True, slots=True)
class LocalHealthStatus:
    """Health check result for one local inference endpoint."""

    name: str
    healthy: bool
    status_code: int | None
    latency_ms: float
    error: str | None = None


class LocalServerHealthChecker:
    """Probes local inference servers and picks the first healthy fallback endpoint."""

    def __init__(
        self,
        *,
        timeout_seconds: float = 2.0,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self._timeout = timeout_seconds
        self._http_client = http_client

    async def check(self, endpoint: LocalEndpoint) -> LocalHealthStatus:
        """Probe endpoint health URL and return LocalHealthStatus."""
        url = endpoint.effective_health_url()
        start = time.monotonic()
        try:
            if self._http_client is not None:
                resp = await self._http_client.get(url)
            else:
                async with httpx.AsyncClient(timeout=self._timeout) as client:
                    resp = await client.get(url)
            elapsed = (time.monotonic() - start) * 1000.0
            healthy = 200 <= resp.status_code < 300
            return LocalHealthStatus(
                name=endpoint.name,
                healthy=healthy,
                status_code=resp.status_code,
                latency_ms=elapsed,
                error=None if healthy else f"HTTP {resp.status_code}",
            )
        except Exception as exc:
            elapsed = (time.monotonic() - start) * 1000.0
            return LocalHealthStatus(
                name=endpoint.name,
                healthy=False,
                status_code=None,
                latency_ms=elapsed,
                error=type(exc).__name__,
            )

    async def select_healthy(
        self,
        primary: LocalEndpoint,
        fallbacks: Sequence[LocalEndpoint] = (),
    ) -> tuple[LocalEndpoint | None, tuple[LocalHealthStatus, ...]]:
        """Check primary then fallbacks in order, returning first healthy endpoint."""
        statuses: list[LocalHealthStatus] = []
        for candidate in (primary, *fallbacks):
            status = await self.check(candidate)
            statuses.append(status)
            if status.healthy:
                return candidate, tuple(statuses)
        return None, tuple(statuses)


__all__ = [
    "LocalBackend",
    "LocalEndpoint",
    "LocalHealthStatus",
    "LocalServerHealthChecker",
]
