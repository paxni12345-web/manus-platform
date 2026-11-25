"""Safe retry and exponential backoff helpers for idempotent requests."""

from __future__ import annotations

import asyncio
import random
import time
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from typing import TypeVar

import httpx

T = TypeVar("T")

IDEMPOTENT_METHODS: frozenset[str] = frozenset(
    {"GET", "HEAD", "OPTIONS", "PUT", "DELETE"}
)
RETRYABLE_STATUS_CODES: frozenset[int] = frozenset({408, 429, 500, 502, 503, 504})


@dataclass(frozen=True, slots=True)
class RetryPolicy:
    """Configuration for bounded exponential backoff with jitter."""

    max_retries: int = 3
    base_delay_seconds: float = 0.25
    max_delay_seconds: float = 8.0
    jitter_ratio: float = 0.2


def is_retryable_request(
    method: str,
    headers: Mapping[str, str] | None = None,
) -> bool:
    """Return True only for idempotent HTTP methods or requests with Idempotency-Key."""
    upper_method = method.upper()
    if upper_method in IDEMPOTENT_METHODS:
        return True
    if headers:
        for key, value in headers.items():
            if key.lower() == "idempotency-key" and value.strip():
                return True
    return False


def compute_backoff(attempt: int, policy: RetryPolicy) -> float:
    """Compute bounded exponential backoff with deterministic-range jitter."""
    exp = float(min(policy.max_delay_seconds, policy.base_delay_seconds * (2**attempt)))
    jitter = exp * policy.jitter_ratio * (random.random() * 2.0 - 1.0)  # noqa: S311
    return float(max(0.0, exp + jitter))


def should_retry_response(
    method: str,
    status_code: int,
    headers: Mapping[str, str] | None = None,
) -> bool:
    """Determine if a response status is safe and eligible for retry."""
    return status_code in RETRYABLE_STATUS_CODES and is_retryable_request(
        method, headers
    )


def retry_sync(
    fn: Callable[[], httpx.Response],
    *,
    method: str,
    headers: Mapping[str, str] | None = None,
    policy: RetryPolicy | None = None,
) -> httpx.Response:
    """Execute ``fn`` with retries when the request is idempotent."""
    cfg = policy or RetryPolicy()
    can_retry = is_retryable_request(method, headers)
    max_attempts = cfg.max_retries if can_retry else 0

    last_exc: Exception | None = None
    for attempt in range(max_attempts + 1):
        try:
            response = fn()
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            last_exc = exc
            if attempt >= max_attempts:
                raise
            time.sleep(compute_backoff(attempt, cfg))
            continue

        if attempt < max_attempts and should_retry_response(
            method, response.status_code, headers
        ):
            time.sleep(compute_backoff(attempt, cfg))
            continue
        return response

    if last_exc is not None:
        raise last_exc
    raise RuntimeError("Unreachable retry state")


async def retry_async(
    fn: Callable[[], Awaitable[httpx.Response]],
    *,
    method: str,
    headers: Mapping[str, str] | None = None,
    policy: RetryPolicy | None = None,
) -> httpx.Response:
    """Asynchronously execute ``fn`` with retries when the request is idempotent."""
    cfg = policy or RetryPolicy()
    can_retry = is_retryable_request(method, headers)
    max_attempts = cfg.max_retries if can_retry else 0

    last_exc: Exception | None = None
    for attempt in range(max_attempts + 1):
        try:
            response = await fn()
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            last_exc = exc
            if attempt >= max_attempts:
                raise
            await asyncio.sleep(compute_backoff(attempt, cfg))
            continue

        if attempt < max_attempts and should_retry_response(
            method, response.status_code, headers
        ):
            await asyncio.sleep(compute_backoff(attempt, cfg))
            continue
        return response

    if last_exc is not None:
        raise last_exc
    raise RuntimeError("Unreachable retry state")
