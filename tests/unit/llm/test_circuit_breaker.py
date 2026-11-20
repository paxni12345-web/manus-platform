"""Unit tests for packages/llm/circuit_breaker.py."""

from __future__ import annotations

import pytest

from packages.llm.circuit_breaker import (
    CircuitBreaker,
    CircuitBreakerConfig,
    CircuitBreakerOpenError,
    CircuitBreakerRegistry,
    CircuitState,
    is_breaker_trip_error,
)
from packages.llm.errors import (
    LLMBadRequestError,
    LLMContextTooLongError,
    LLMOverloadedError,
    LLMTimeoutError,
)
from tests.conftest import FakeClock


@pytest.mark.unit
def test_circuit_breaker_closed_open_half_open_closed_lifecycle(
    fake_clock: FakeClock,
) -> None:
    """Breaker trips closed -> open -> half_open -> closed across cooldown and trial."""
    breaker = CircuitBreaker(
        "anthropic",
        config=CircuitBreakerConfig(
            failure_threshold=2,
            recovery_timeout_seconds=10.0,
            half_open_max_calls=1,
            success_threshold=1,
        ),
        clock_fn=lambda: float(fake_clock.now()),
    )

    assert breaker.state == CircuitState.closed
    breaker.acquire_permission()
    breaker.record_failure(LLMOverloadedError())
    assert breaker.snapshot().state == CircuitState.closed

    breaker.record_failure(LLMTimeoutError())
    assert breaker.snapshot().state == CircuitState.open
    with pytest.raises(CircuitBreakerOpenError) as exc_info:
        breaker.acquire_permission()
    assert exc_info.value.retry_after == pytest.approx(10.0)

    fake_clock.advance(5)
    assert breaker.snapshot().state == CircuitState.open

    fake_clock.advance(5)
    assert breaker.snapshot().state == CircuitState.half_open

    breaker.acquire_permission()
    with pytest.raises(CircuitBreakerOpenError):
        breaker.acquire_permission()

    breaker.record_success()
    assert breaker.snapshot().state == CircuitState.closed
    assert breaker.snapshot().failure_count == 0


@pytest.mark.unit
def test_circuit_breaker_reopens_on_half_open_failure(fake_clock: FakeClock) -> None:
    """A failed half-open trial immediately re-opens the circuit."""
    breaker = CircuitBreaker(
        "gemini",
        config=CircuitBreakerConfig(failure_threshold=1, recovery_timeout_seconds=15.0),
        clock_fn=lambda: float(fake_clock.now()),
    )

    breaker.record_failure(LLMOverloadedError())
    assert breaker.snapshot().state == CircuitState.open

    fake_clock.advance(15)
    assert breaker.snapshot().state == CircuitState.half_open

    breaker.acquire_permission()
    breaker.record_failure(LLMOverloadedError())
    assert breaker.snapshot().state == CircuitState.open


@pytest.mark.unit
def test_circuit_breaker_does_not_trip_on_400_or_caller_errors() -> None:
    """BadRequest (400/422) and ContextTooLong never increment failures or open."""
    assert is_breaker_trip_error(LLMBadRequestError(status_code=400)) is False
    assert is_breaker_trip_error(LLMContextTooLongError()) is False
    assert is_breaker_trip_error(ValueError("client mistake")) is False
    assert is_breaker_trip_error(LLMOverloadedError()) is True

    breaker = CircuitBreaker(
        "openai-compat",
        config=CircuitBreakerConfig(failure_threshold=1),
    )
    breaker.record_failure(LLMBadRequestError("invalid json", status_code=400))
    breaker.record_failure(LLMContextTooLongError("too long"))
    assert breaker.state == CircuitState.closed
    assert breaker.snapshot().failure_count == 0


@pytest.mark.unit
async def test_circuit_breaker_call_helper_and_registry() -> None:
    """CircuitBreaker.call() and CircuitBreakerRegistry isolate providers cleanly."""
    reg = CircuitBreakerRegistry(config=CircuitBreakerConfig(failure_threshold=1))
    anth = reg.get("anthropic")
    gem = reg.get("gemini")

    async def _fail() -> str:
        raise LLMOverloadedError("503")

    async def _ok() -> str:
        return "healthy"

    with pytest.raises(LLMOverloadedError):
        await anth.call(_fail)
    assert anth.state == CircuitState.open
    assert gem.state == CircuitState.closed
    assert await gem.call(_ok) == "healthy"

    snaps = reg.snapshots()
    assert snaps["anthropic"].state == CircuitState.open
    assert snaps["gemini"].state == CircuitState.closed

    reg.reset_all()
    assert reg.get("anthropic").state == CircuitState.closed
