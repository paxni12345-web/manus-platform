"""Unit tests for packages/llm/retry.py."""

from __future__ import annotations

import pytest

from packages.llm.errors import (
    LLMAuthError,
    LLMBadRequestError,
    LLMContextTooLongError,
    LLMOverloadedError,
    LLMRateLimitedError,
    LLMTimeoutError,
)
from packages.llm.retry import (
    RetryAttemptEvent,
    RetryPolicy,
    compute_backoff_delay,
    is_retryable_error,
    retry_async,
)


@pytest.mark.unit
def test_is_retryable_error_distinguishes_transient_vs_caller_errors() -> None:
    """429/5xx/timeout/connection retry; 400/401/context-too-long do not."""
    assert is_retryable_error(LLMRateLimitedError()) is True
    assert is_retryable_error(LLMOverloadedError()) is True
    assert is_retryable_error(LLMTimeoutError()) is True
    assert is_retryable_error(TimeoutError("timed out")) is True
    assert is_retryable_error(ConnectionError("reset")) is True

    assert is_retryable_error(LLMBadRequestError(status_code=400)) is False
    assert is_retryable_error(LLMAuthError()) is False
    assert is_retryable_error(LLMContextTooLongError()) is False
    assert is_retryable_error(ValueError("bad input")) is False


@pytest.mark.unit
def test_compute_backoff_delay_schedule_jitter_and_retry_after() -> None:
    """Exponential schedule caps at max_delay, applies jitter, honors retry_after."""
    policy = RetryPolicy(
        base_delay_seconds=1.0,
        backoff_factor=2.0,
        max_delay_seconds=5.0,
        jitter_ratio=0.25,
    )

    assert compute_backoff_delay(1, policy, jitter_sample=0.0) == pytest.approx(1.0)
    assert compute_backoff_delay(2, policy, jitter_sample=0.0) == pytest.approx(2.0)
    assert compute_backoff_delay(3, policy, jitter_sample=0.0) == pytest.approx(4.0)
    assert compute_backoff_delay(4, policy, jitter_sample=0.0) == pytest.approx(5.0)
    assert compute_backoff_delay(2, policy, jitter_sample=-1.0) == pytest.approx(1.5)
    assert compute_backoff_delay(2, policy, jitter_sample=1.0) == pytest.approx(2.5)
    assert compute_backoff_delay(
        1, policy, retry_after=7.5, jitter_sample=0.0
    ) == pytest.approx(7.5)

    with pytest.raises(ValueError, match="attempt"):
        compute_backoff_delay(0, policy)


@pytest.mark.unit
async def test_retry_async_succeeds_after_transient_failures() -> None:
    """Retries transient errors with deterministic sleep delays and emits telemetry."""
    sleeps: list[float] = []
    events: list[RetryAttemptEvent] = []
    calls = 0

    async def _sleep(secs: float) -> None:
        sleeps.append(secs)

    async def _fn() -> str:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise LLMRateLimitedError(provider="anthropic", retry_after=3.0)
        if calls == 2:
            raise LLMOverloadedError(provider="anthropic")
        return "ok"

    policy = RetryPolicy(
        max_attempts=4,
        base_delay_seconds=1.0,
        backoff_factor=2.0,
        jitter_ratio=0.0,
        max_total_seconds=20.0,
    )
    out = await retry_async(
        _fn,
        policy=policy,
        provider="anthropic",
        model="claude-sonnet-4-6",
        sleep_fn=_sleep,
        clock_fn=lambda: 0.0,
        on_retry=events.append,
        jitter_sample=0.0,
    )

    assert out == "ok"
    assert calls == 3
    assert sleeps == [3.0, 2.0]
    assert [e.attempt for e in events] == [1, 2]
    assert events[0].retry_after == 3.0


@pytest.mark.unit
async def test_retry_async_does_not_retry_bad_request_and_stops_at_max() -> None:
    """Non-retryable 400 raises on first attempt; retryable errors stop at max."""
    sleeps: list[float] = []

    async def _sleep(secs: float) -> None:
        sleeps.append(secs)

    bad_calls = 0

    async def _bad_fn() -> str:
        nonlocal bad_calls
        bad_calls += 1
        raise LLMBadRequestError("invalid payload", status_code=400)

    with pytest.raises(LLMBadRequestError):
        await retry_async(
            _bad_fn,
            policy=RetryPolicy(max_attempts=3),
            sleep_fn=_sleep,
        )
    assert bad_calls == 1
    assert sleeps == []

    overloaded_calls = 0

    async def _always_503() -> str:
        nonlocal overloaded_calls
        overloaded_calls += 1
        raise LLMOverloadedError("down")

    with pytest.raises(LLMOverloadedError):
        await retry_async(
            _always_503,
            policy=RetryPolicy(
                max_attempts=3, base_delay_seconds=0.5, jitter_ratio=0.0
            ),
            sleep_fn=_sleep,
            clock_fn=lambda: 0.0,
        )
    assert overloaded_calls == 3
    assert sleeps == [0.5, 1.0]


@pytest.mark.unit
async def test_retry_async_stops_when_max_total_seconds_exhausted() -> None:
    """Stops retrying immediately when elapsed + delay exceeds max_total_seconds."""
    now = 0.0
    sleeps: list[float] = []

    async def _sleep(secs: float) -> None:
        nonlocal now
        sleeps.append(secs)
        now += secs

    async def _timeout() -> str:
        now_bump = 2.0
        nonlocal now
        now += now_bump
        raise LLMTimeoutError("slow")

    with pytest.raises(LLMTimeoutError):
        await retry_async(
            _timeout,
            policy=RetryPolicy(
                max_attempts=5,
                base_delay_seconds=2.0,
                backoff_factor=2.0,
                jitter_ratio=0.0,
                max_total_seconds=5.0,
            ),
            sleep_fn=_sleep,
            clock_fn=lambda: now,
        )

    assert sleeps == [2.0]
