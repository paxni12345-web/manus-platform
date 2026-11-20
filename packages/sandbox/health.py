"""Sandbox ToolServer /health and /healthz readiness polling with backoff.

Callers: SandboxManager, provider startup routines, and health unit tests.
Constraints: Uses httpx lazily when probing HTTP endpoints; raises on timeout.
"""

from __future__ import annotations

import asyncio
import importlib
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

ProbeFn = Callable[[], Awaitable[bool]]


class SandboxHealthTimeoutError(TimeoutError):
    """Raised when a sandbox does not become healthy before the deadline."""


@dataclass(frozen=True, slots=True)
class HealthCheckResult:
    """Outcome summary returned by single-shot or polled health verification."""

    healthy: bool
    endpoint: str
    attempts: int
    elapsed_s: float
    status_code: int | None = None
    payload: dict[str, Any] | None = None
    last_error: str | None = None


def _is_payload_healthy(payload: Any) -> bool:
    if isinstance(payload, dict):
        status = str(payload.get("status", "ok")).lower()
        return status not in {"unhealthy", "error", "down", "failed"}
    return True


async def check_sandbox_health(
    endpoint: str,
    *,
    path: str = "/healthz",
    auth_token: str = "",
    timeout_s: float = 2.0,
    transport: Any = None,
) -> HealthCheckResult:
    """Perform a single non-throwing HTTP GET probe against ToolServer health."""
    started = time.monotonic()
    clean_ep = endpoint.strip().rstrip("/")
    clean_path = path if path.startswith("/") else f"/{path}"
    try:
        httpx = importlib.import_module("httpx")
    except ImportError as exc:
        return HealthCheckResult(
            healthy=False,
            endpoint=clean_ep,
            attempts=1,
            elapsed_s=time.monotonic() - started,
            last_error=f"httpx unavailable: {exc}",
        )

    headers = {"Accept": "application/json"}
    if auth_token:
        headers["Authorization"] = f"Bearer {auth_token}"
    kwargs: dict[str, Any] = {
        "base_url": clean_ep,
        "headers": headers,
        "timeout": max(0.1, timeout_s),
    }
    if transport is not None:
        kwargs["transport"] = transport

    try:
        async with httpx.AsyncClient(**kwargs) as client:
            resp = await client.get(clean_path)
    except Exception as exc:
        return HealthCheckResult(
            healthy=False,
            endpoint=clean_ep,
            attempts=1,
            elapsed_s=time.monotonic() - started,
            last_error=str(exc),
        )

    elapsed = time.monotonic() - started
    payload: dict[str, Any] | None = None
    try:
        raw = resp.json()
        if isinstance(raw, dict):
            payload = raw
    except Exception:
        payload = None

    ok = int(resp.status_code) == 200 and _is_payload_healthy(payload)
    err = None if ok else f"HTTP {resp.status_code}"
    return HealthCheckResult(
        healthy=ok,
        endpoint=clean_ep,
        attempts=1,
        elapsed_s=elapsed,
        status_code=int(resp.status_code),
        payload=payload,
        last_error=err,
    )


async def wait_until_ready(
    endpoint: str,
    *,
    timeout_s: float = 30.0,
    initial_delay_s: float = 0.05,
    max_delay_s: float = 1.0,
    backoff_factor: float = 2.0,
    path: str = "/healthz",
    auth_token: str = "",
    probe: ProbeFn | None = None,
    transport: Any = None,
    clock: Callable[[], float] | None = None,
    sleep: Callable[[float], Awaitable[None]] | None = None,
) -> HealthCheckResult:
    """Poll sandbox health with exponential backoff until ready or timeout_s."""
    if timeout_s <= 0:
        raise ValueError("timeout_s must be positive")
    if initial_delay_s < 0 or max_delay_s < initial_delay_s or backoff_factor < 1.0:
        raise ValueError("Invalid backoff configuration")

    now_fn = clock or time.monotonic
    sleep_fn = sleep or asyncio.sleep
    started = now_fn()
    deadline = started + timeout_s
    delay = initial_delay_s
    attempts = 0
    last_err = "not checked"
    last_status: int | None = None
    last_payload: dict[str, Any] | None = None

    while True:
        attempts += 1
        if probe is not None:
            try:
                ok = bool(await probe())
                last_err = "probe returned False" if not ok else ""
            except Exception as exc:
                ok = False
                last_err = str(exc)
        else:
            remaining = max(0.05, deadline - now_fn())
            res = await check_sandbox_health(
                endpoint,
                path=path,
                auth_token=auth_token,
                timeout_s=min(2.0, remaining),
                transport=transport,
            )
            ok = res.healthy
            last_status = res.status_code
            last_payload = res.payload
            last_err = res.last_error or "unhealthy"

        elapsed = max(0.0, now_fn() - started)
        if ok:
            return HealthCheckResult(
                healthy=True,
                endpoint=endpoint.strip().rstrip("/"),
                attempts=attempts,
                elapsed_s=elapsed,
                status_code=last_status,
                payload=last_payload,
            )

        remaining = deadline - now_fn()
        if remaining <= 0:
            raise SandboxHealthTimeoutError(
                f"Sandbox at {endpoint} not ready within {timeout_s:.2f}s "
                f"after {attempts} attempts: {last_err}"
            )
        await sleep_fn(min(delay, remaining))
        delay = min(max_delay_s, max(delay, 0.001) * backoff_factor)


__all__ = [
    "HealthCheckResult",
    "ProbeFn",
    "SandboxHealthTimeoutError",
    "check_sandbox_health",
    "wait_until_ready",
]
