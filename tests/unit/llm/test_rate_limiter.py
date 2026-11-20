"""Unit tests for packages/llm/rate_limiter.py."""

from __future__ import annotations

import asyncio
from typing import Any

import pytest

from packages.llm.errors import LLMRateLimitedError
from packages.llm.rate_limiter import RateLimitConfig, RateLimiter


@pytest.mark.unit
async def test_rate_limiter_rpm_and_tpm_with_fakeredis(fake_redis: Any) -> None:
    """Enforces RPM and TPM limits and refills tokens deterministically over time."""
    now = 100.0
    limiter = RateLimiter(
        redis_client=fake_redis,
        provider_configs={
            "anthropic": RateLimitConfig(rpm=2, tpm=1_000, wait_timeout_seconds=5.0)
        },
        clock_fn=lambda: now,
    )

    d1 = await limiter.try_acquire("anthropic:key1", tokens=400)
    d2 = await limiter.try_acquire("anthropic:key1", tokens=400)
    d3 = await limiter.try_acquire("anthropic:key1", tokens=100)

    assert d1.allowed is True
    assert d2.allowed is True
    assert d3.allowed is False
    assert d3.wait_seconds >= 29.0

    # After 30 seconds, 1 request (rpm=2 => 1 req / 30s) and 500 tokens refill.
    now += 30.0
    d4 = await limiter.try_acquire("anthropic:key1", tokens=200)
    assert d4.allowed is True


@pytest.mark.unit
async def test_rate_limiter_multi_worker_concurrency_with_fakeredis(
    fake_redis: Any,
) -> None:
    """Concurrent workers sharing Redis never exceed configured RPM bucket."""
    cfg = RateLimitConfig(rpm=5, tpm=100_000)
    workers = [
        RateLimiter(
            redis_client=fake_redis,
            default_config=cfg,
            clock_fn=lambda: 1_000.0,
        )
        for _ in range(12)
    ]

    decisions = await asyncio.gather(
        *(worker.try_acquire("shared-key", tokens=100) for worker in workers)
    )
    allowed_count = sum(1 for d in decisions if d.allowed)
    denied_count = sum(1 for d in decisions if not d.allowed)

    assert allowed_count == 5
    assert denied_count == 7


@pytest.mark.unit
async def test_rate_limiter_acquire_wait_and_error_paths() -> None:
    """Raises LLMRateLimitedError on TPM/no-wait limits and sleeps when allowed."""
    now = 0.0
    sleeps: list[float] = []

    async def _sleep(secs: float) -> None:
        nonlocal now
        sleeps.append(secs)
        now += secs

    limiter = RateLimiter(
        default_config=RateLimitConfig(rpm=60, tpm=500, wait_timeout_seconds=5.0),
        clock_fn=lambda: now,
        sleep_fn=_sleep,
    )

    with pytest.raises(LLMRateLimitedError, match="exceeds TPM limit"):
        await limiter.acquire("gemini", tokens=600)

    first = await limiter.acquire("gemini", tokens=400, wait=False)
    assert first.allowed is True

    # Remaining tokens = 100; requesting 200 without wait raises immediately.
    with pytest.raises(LLMRateLimitedError) as exc_info:
        await limiter.acquire("gemini", tokens=200, wait=False)
    assert exc_info.value.retry_after is not None and exc_info.value.retry_after > 0

    # Need 100 more tokens at 500/60 = 8.33 tok/s (~12s):
    # 5s budget raises while 15s budget sleeps and succeeds.
    with pytest.raises(LLMRateLimitedError):
        await limiter.acquire("gemini", tokens=200, wait=True, max_wait_seconds=5.0)

    recovered = await limiter.acquire(
        "gemini", tokens=200, wait=True, max_wait_seconds=15.0
    )
    assert recovered.allowed is True
    assert len(sleeps) == 1
    assert sleeps[0] >= 11.9
