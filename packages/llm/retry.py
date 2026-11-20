"""Async retry executor with exponential backoff, jitter, and Retry-After support.

Callers: packages/llm/fallback_chain.py, packages/llm/client.py, and unit tests.
Constraints: Never retries BadRequest/Auth/ContextTooLong; enforces max attempts/time.
"""

from __future__ import annotations

import asyncio
import random
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Final

from pydantic import BaseModel, ConfigDict, Field

from packages.llm.errors import LLMError
from packages.observability.logging import get_logger

_RNG: Final[random.SystemRandom] = random.SystemRandom()
_LOG = get_logger("manus.llm.retry")


class RetryPolicy(BaseModel):
    """Immutable backoff and retry budget configuration for transient LLM errors."""

    model_config = ConfigDict(frozen=True)

    max_attempts: int = Field(default=3, ge=1, le=20)
    base_delay_seconds: float = Field(default=0.5, ge=0.0)
    max_delay_seconds: float = Field(default=30.0, gt=0.0)
    backoff_factor: float = Field(default=2.0, ge=1.0)
    jitter_ratio: float = Field(default=0.25, ge=0.0, le=1.0)
    max_total_seconds: float | None = Field(default=60.0, gt=0.0)


@dataclass(frozen=True, slots=True)
class RetryAttemptEvent:
    """Telemetry snapshot emitted immediately before sleeping prior to a retry."""

    attempt: int
    delay_seconds: float
    error_type: str
    retry_after: float | None
    provider: str | None = None
    model: str | None = None


def is_retryable_error(exc: BaseException) -> bool:
    """Return True if exc represents a transient error safe to retry."""
    if isinstance(exc, LLMError):
        return bool(exc.retryable)
    return isinstance(exc, TimeoutError | ConnectionError | asyncio.TimeoutError)


def compute_backoff_delay(
    attempt: int,
    policy: RetryPolicy,
    *,
    retry_after: float | None = None,
    jitter_sample: float | None = None,
) -> float:
    """Compute bounded exponential backoff with jitter and optional Retry-After."""
    if attempt < 1:
        raise ValueError("attempt must be >= 1")
    exp_delay = min(
        policy.max_delay_seconds,
        policy.base_delay_seconds * (policy.backoff_factor ** (attempt - 1)),
    )
    if policy.jitter_ratio > 0.0 and exp_delay > 0.0:
        unit = (
            _RNG.uniform(-1.0, 1.0)
            if jitter_sample is None
            else max(-1.0, min(1.0, jitter_sample))
        )
        delay = max(
            0.0,
            min(
                policy.max_delay_seconds, exp_delay * (1.0 + unit * policy.jitter_ratio)
            ),
        )
    else:
        delay = exp_delay
    if retry_after is not None and retry_after > 0.0:
        return max(delay, float(retry_after))
    return delay


async def retry_async[T](
    fn: Callable[[], Awaitable[T]],
    *,
    policy: RetryPolicy | None = None,
    provider: str | None = None,
    model: str | None = None,
    sleep_fn: Callable[[float], Awaitable[object]] = asyncio.sleep,
    clock_fn: Callable[[], float] = time.monotonic,
    on_retry: Callable[[RetryAttemptEvent], None] | None = None,
    jitter_sample: float | None = None,
) -> T:
    """Execute async fn with bounded retries on transient LLM and transport errors."""
    cfg = policy or RetryPolicy()
    started = clock_fn()

    for attempt in range(1, cfg.max_attempts + 1):
        try:
            return await fn()
        except Exception as exc:
            if not is_retryable_error(exc) or attempt >= cfg.max_attempts:
                raise
            retry_after = exc.retry_after if isinstance(exc, LLMError) else None
            delay = compute_backoff_delay(
                attempt, cfg, retry_after=retry_after, jitter_sample=jitter_sample
            )
            elapsed = max(0.0, clock_fn() - started)
            if (
                cfg.max_total_seconds is not None
                and elapsed + delay > cfg.max_total_seconds
            ):
                _LOG.warning(
                    "llm_retry_budget_exhausted",
                    attempt=attempt,
                    elapsed_s=round(elapsed, 4),
                    next_delay_s=round(delay, 4),
                    max_total_s=cfg.max_total_seconds,
                    provider=provider,
                    model=model,
                )
                raise
            event = RetryAttemptEvent(
                attempt=attempt,
                delay_seconds=delay,
                error_type=type(exc).__name__,
                retry_after=retry_after,
                provider=provider,
                model=model,
            )
            _LOG.warning(
                "llm_retrying_request",
                attempt=attempt,
                delay_seconds=round(delay, 4),
                error_type=event.error_type,
                provider=provider,
                model=model,
            )
            if on_retry is not None:
                on_retry(event)
            if delay > 0.0:
                await sleep_fn(delay)

    raise AssertionError("unreachable")  # pragma: no cover


__all__ = [
    "RetryAttemptEvent",
    "RetryPolicy",
    "compute_backoff_delay",
    "is_retryable_error",
    "retry_async",
]
