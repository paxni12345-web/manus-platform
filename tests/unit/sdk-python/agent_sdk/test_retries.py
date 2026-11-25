"""Unit tests for agent_sdk.retries ensuring non-idempotent POST is not retried."""

from __future__ import annotations

import httpx
from agent_sdk.retries import (
    RetryPolicy,
    compute_backoff,
    is_retryable_request,
    retry_async,
    retry_sync,
)


def test_post_without_idempotency_key_is_never_retried() -> None:
    assert is_retryable_request("GET") is True
    assert is_retryable_request("POST") is False
    assert is_retryable_request("POST", {"Idempotency-Key": "idem-1"}) is True

    calls = 0

    def post_once() -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(503, json={"error": "busy"})

    resp = retry_sync(
        post_once,
        method="POST",
        policy=RetryPolicy(max_retries=3, base_delay_seconds=0.0),
    )
    assert resp.status_code == 503
    assert calls == 1


def test_post_with_idempotency_key_and_get_are_retried() -> None:
    calls = 0

    def post_idem() -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls < 3:
            return httpx.Response(502)
        return httpx.Response(201, json={"id": "t1"})

    resp = retry_sync(
        post_idem,
        method="POST",
        headers={"Idempotency-Key": "k-1"},
        policy=RetryPolicy(max_retries=3, base_delay_seconds=0.0, jitter_ratio=0.0),
    )
    assert resp.status_code == 201
    assert calls == 3

    backoff = compute_backoff(
        2, RetryPolicy(base_delay_seconds=0.5, max_delay_seconds=1.5, jitter_ratio=0.0)
    )
    assert backoff == 1.5


async def test_retry_async_retries_get_on_transport_error() -> None:
    calls = 0

    async def get_flaky() -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise httpx.ReadTimeout("timeout")
        return httpx.Response(200, json={"ok": True})

    resp = await retry_async(
        get_flaky,
        method="GET",
        policy=RetryPolicy(max_retries=2, base_delay_seconds=0.0, jitter_ratio=0.0),
    )
    assert resp.status_code == 200
    assert calls == 2
