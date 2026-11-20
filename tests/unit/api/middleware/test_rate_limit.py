"""Unit tests for Redis sliding-window rate-limiting middleware and Retry-After."""

from __future__ import annotations

from typing import Any

import fakeredis.aioredis
import httpx
import pytest
from fastapi import FastAPI, Request

from apps.api.middleware.auth import AuthPrincipal
from apps.api.middleware.rate_limit import (
    RateLimitMiddleware,
    RateLimitRule,
    SlidingWindowRateLimiter,
)
from packages.contracts.errors import AppError, ErrorCode


@pytest.mark.asyncio
async def test_sliding_window_redis_exceeds_limit_and_recovers_after_window() -> None:
    redis = fakeredis.aioredis.FakeRedis()
    now_val = [1_700_000_000.0]
    limiter = SlidingWindowRateLimiter(
        redis, default_limit=3, default_window_seconds=10, clock=lambda: now_val[0]
    )

    r1 = await limiter.check("user:u1")
    r2 = await limiter.check("user:u1")
    r3 = await limiter.check("user:u1")
    assert (r1.allowed, r2.allowed, r3.allowed) == (True, True, True)
    assert r3.remaining == 0

    blocked = await limiter.check("user:u1")
    assert blocked.allowed is False
    assert blocked.retry_after_seconds == 10
    assert blocked.to_headers()["Retry-After"] == "10"

    with pytest.raises(AppError) as exc_info:
        await limiter.enforce("user:u1")
    assert exc_info.value.code == ErrorCode.RATE_LIMITED

    now_val[0] += 11.0
    recovered = await limiter.check("user:u1")
    assert recovered.allowed is True
    assert recovered.remaining == 2
    await redis.aclose()


@pytest.mark.asyncio
async def test_rate_limit_middleware_returns_429_with_retry_after_header() -> None:
    redis = fakeredis.aioredis.FakeRedis()
    clock_val = [1_700_000_000.0]
    limiter = SlidingWindowRateLimiter(
        redis, default_limit=2, default_window_seconds=30, clock=lambda: clock_val[0]
    )

    inner = FastAPI()

    @inner.get("/v1/tasks")
    async def list_tasks(request: Request) -> dict[str, Any]:
        _ = request
        return {"items": []}

    @inner.get("/healthz")
    async def healthz() -> dict[str, str]:
        return {"status": "ok"}

    app = RateLimitMiddleware(
        inner,
        limiter=limiter,
        rule_resolver=lambda _m, _p: RateLimitRule(
            limit=2, window_seconds=30, bucket="tasks"
        ),
    )

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://localhost:8000"
    ) as client:
        ok1 = await client.get("/v1/tasks", headers={"X-Forwarded-For": "203.0.113.10"})
        ok2 = await client.get("/v1/tasks", headers={"X-Forwarded-For": "203.0.113.10"})
        assert ok1.status_code == 200
        assert ok1.headers["x-ratelimit-limit"] == "2"
        assert ok1.headers["x-ratelimit-remaining"] == "1"
        assert ok2.status_code == 200
        assert ok2.headers["x-ratelimit-remaining"] == "0"

        exceeded = await client.get(
            "/v1/tasks", headers={"X-Forwarded-For": "203.0.113.10"}
        )
        assert exceeded.status_code == 429
        assert int(exceeded.headers["retry-after"]) >= 1
        body = exceeded.json()
        assert body["code"] == "RATE_LIMITED"
        assert body["retryable"] is True

        # Exempt path /healthz and distinct IP are unaffected.
        assert (
            await client.get("/healthz", headers={"X-Forwarded-For": "203.0.113.10"})
        ).status_code == 200
        assert (
            await client.get("/v1/tasks", headers={"X-Forwarded-For": "198.51.100.7"})
        ).status_code == 200

    await redis.aclose()


@pytest.mark.asyncio
async def test_memory_fallback_and_authenticated_principal_isolation() -> None:
    limiter = SlidingWindowRateLimiter(None, default_limit=1, default_window_seconds=60)

    async def fake_app(scope: dict[str, Any], receive: Any, send: Any) -> None:
        _ = (scope, receive)
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b'{"ok":true}'})

    mw = RateLimitMiddleware(
        fake_app,
        limiter=limiter,
        rule_resolver=lambda _m, _p: RateLimitRule(limit=1, window_seconds=60),
    )

    statuses: list[int] = []

    async def recv() -> dict[str, Any]:
        return {"type": "http.request", "body": b""}

    async def send(msg: dict[str, Any]) -> None:
        if msg["type"] == "http.response.start":
            statuses.append(msg["status"])

    scope_a = {
        "type": "http",
        "method": "POST",
        "path": "/v1/tasks",
        "headers": [],
        "state": {"auth": AuthPrincipal(user_id="usr_a", email="a@example.com")},
    }
    scope_b = {
        "type": "http",
        "method": "POST",
        "path": "/v1/tasks",
        "headers": [],
        "state": {"auth": AuthPrincipal(user_id="usr_b", email="b@example.com")},
    }
    await mw(scope_a, recv, send)
    await mw(scope_a, recv, send)
    await mw(scope_b, recv, send)
    assert statuses == [200, 429, 200]
