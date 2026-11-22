"""Unit tests for spec_engine.rate_policy concurrent bucket enforcement."""

from __future__ import annotations

import asyncio

from packages.connectors.errors import RateLimitedError
from packages.connectors.spec_engine.rate_policy import SpecRatePolicy
from packages.connectors.spec_engine.schema import SpecRateLimitConfig


async def test_concurrent_acquire_respects_burst_limit() -> None:
    policy = SpecRatePolicy(SpecRateLimitConfig(requests_per_second=1.0, burst=3))

    async def _try_acquire() -> bool:
        try:
            await policy.acquire("github", "acc-1")
            return True
        except RateLimitedError:
            return False

    results = await asyncio.gather(*[_try_acquire() for _ in range(8)])
    assert sum(1 for ok in results if ok) == 3
    assert sum(1 for ok in results if not ok) == 5


async def test_retry_after_header_blocks_subsequent_calls() -> None:
    policy = SpecRatePolicy(SpecRateLimitConfig(requests_per_second=10.0, burst=5))
    await policy.update_from_headers("slack", "acc-2", {"Retry-After": "5"})
    try:
        await policy.acquire("slack", "acc-2")
        raise AssertionError("Expected RateLimitedError")
    except RateLimitedError as exc:
        assert exc.retry_after_s is not None and exc.retry_after_s > 0
