"""Unit tests for `packages.connectors.rate_limiter`."""

from __future__ import annotations

import asyncio

import pytest

from packages.connectors.errors import RateLimitedError
from packages.connectors.rate_limiter import ConnectorRateLimiter


@pytest.mark.asyncio
async def test_rate_limiter_enforces_capacity_and_retry_after() -> None:
    limiter = ConnectorRateLimiter(capacity=3.0, refill_per_second=0.0)
    results = await asyncio.gather(
        limiter.acquire("slack", "acct-1"),
        limiter.acquire("slack", "acct-1"),
        limiter.acquire("slack", "acct-1"),
        limiter.acquire("slack", "acct-1"),
        return_exceptions=True,
    )
    errors = [r for r in results if isinstance(r, RateLimitedError)]
    assert len(errors) == 1

    await limiter.set_retry_after("slack", "acct-2", 5.0)
    with pytest.raises(RateLimitedError) as exc_info:
        await limiter.acquire("slack", "acct-2")
    assert exc_info.value.retry_after_s is not None
