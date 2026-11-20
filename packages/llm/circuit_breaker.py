"""Provider circuit breaker tracking closed, open, and half-open failure states.

Callers: packages/llm/fallback_chain.py, packages/llm/client.py, and unit tests.
Constraints: Opens only on provider faults (not 400/422); recovers via half-open trial.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.errors import ErrorCode
from packages.llm.errors import LLMBadRequestError, LLMContextTooLongError, LLMError
from packages.observability.logging import get_logger

_LOG = get_logger("manus.llm.circuit_breaker")


class CircuitState(StrEnum):
    """Lifecycle states of a provider circuit breaker."""

    closed = "closed"
    open = "open"
    half_open = "half_open"


class CircuitBreakerOpenError(LLMError):
    """Raised immediately when calls target a provider whose circuit is open."""

    def __init__(self, provider: str, *, retry_after: float | None = None) -> None:
        super().__init__(
            f"Circuit breaker is open for provider {provider!r}",
            code=ErrorCode.LLM_OVERLOADED,
            provider=provider,
            retry_after=retry_after,
            retryable=True,
            http_status=503,
            hint="Fail over to secondary LLM provider until recovery timeout elapses.",
        )


class CircuitBreakerConfig(BaseModel):
    """Thresholds and cooldown timings governing circuit transitions."""

    model_config = ConfigDict(frozen=True)

    failure_threshold: int = Field(default=5, ge=1)
    recovery_timeout_seconds: float = Field(default=30.0, gt=0.0)
    half_open_max_calls: int = Field(default=1, ge=1)
    success_threshold: int = Field(default=1, ge=1)


@dataclass(frozen=True, slots=True)
class CircuitBreakerSnapshot:
    """Observable status snapshot of one provider's circuit breaker."""

    provider: str
    state: CircuitState
    failure_count: int
    opened_at: float | None


def is_breaker_trip_error(exc: BaseException) -> bool:
    """Return True if exc indicates provider unhealthiness rather than caller error."""
    if isinstance(exc, LLMBadRequestError | LLMContextTooLongError):
        return False
    return not isinstance(exc, ValueError | TypeError)


class CircuitBreaker:
    """Thread-safe closed -> open -> half_open state machine for one LLM provider."""

    def __init__(
        self,
        provider: str,
        *,
        config: CircuitBreakerConfig | None = None,
        clock_fn: Callable[[], float] = time.monotonic,
    ) -> None:
        self.provider = provider
        self.config = config or CircuitBreakerConfig()
        self._clock = clock_fn
        self._lock = threading.Lock()
        self._state = CircuitState.closed
        self._failures = 0
        self._opened_at: float | None = None
        self._half_open_in_flight = 0
        self._half_open_successes = 0

    def _refresh_locked(self, now: float) -> CircuitState:
        if (
            self._state == CircuitState.open
            and self._opened_at is not None
            and (now - self._opened_at) >= self.config.recovery_timeout_seconds
        ):
            self._state = CircuitState.half_open
            self._half_open_in_flight = 0
            self._half_open_successes = 0
            _LOG.info("circuit_breaker_half_open", provider=self.provider)
        return self._state

    @property
    def state(self) -> CircuitState:
        """Current effective state, promoting open -> half_open after cooldown."""
        with self._lock:
            return self._refresh_locked(self._clock())

    def snapshot(self) -> CircuitBreakerSnapshot:
        """Return an immutable snapshot of breaker state and failure count."""
        with self._lock:
            st = self._refresh_locked(self._clock())
            return CircuitBreakerSnapshot(
                self.provider, st, self._failures, self._opened_at
            )

    def acquire_permission(self) -> None:
        """Authorize a single request or raise CircuitBreakerOpenError."""
        with self._lock:
            now = self._clock()
            st = self._refresh_locked(now)
            if st == CircuitState.closed:
                return
            if st == CircuitState.open:
                rem = self.config.recovery_timeout_seconds - (
                    now - (self._opened_at or now)
                )
                raise CircuitBreakerOpenError(self.provider, retry_after=max(0.0, rem))
            if self._half_open_in_flight >= self.config.half_open_max_calls:
                raise CircuitBreakerOpenError(self.provider, retry_after=1.0)
            self._half_open_in_flight += 1

    def record_success(self) -> None:
        """Record a successful call and close the circuit once recovered."""
        with self._lock:
            st = self._refresh_locked(self._clock())
            if st == CircuitState.half_open:
                self._half_open_in_flight = max(0, self._half_open_in_flight - 1)
                self._half_open_successes += 1
                if self._half_open_successes >= self.config.success_threshold:
                    self._state = CircuitState.closed
                    self._failures = 0
                    self._opened_at = None
                    _LOG.info("circuit_breaker_closed", provider=self.provider)
            else:
                self._failures = 0
                self._opened_at = None

    def record_failure(self, exc: BaseException | None = None) -> None:
        """Record a provider failure and trip the breaker once threshold is reached."""
        with self._lock:
            now = self._clock()
            st = self._refresh_locked(now)
            if st == CircuitState.half_open:
                self._half_open_in_flight = max(0, self._half_open_in_flight - 1)
            if exc is not None and not is_breaker_trip_error(exc):
                return
            if st == CircuitState.half_open:
                self._state = CircuitState.open
                self._opened_at = now
                self._failures = self.config.failure_threshold
                _LOG.warning("circuit_breaker_reopened", provider=self.provider)
                return
            self._failures += 1
            if self._failures >= self.config.failure_threshold:
                self._state = CircuitState.open
                self._opened_at = now
                _LOG.warning(
                    "circuit_breaker_opened",
                    provider=self.provider,
                    failure_count=self._failures,
                )

    def reset(self) -> None:
        """Force reset breaker state back to closed."""
        with self._lock:
            self._state = CircuitState.closed
            self._failures = 0
            self._opened_at = None
            self._half_open_in_flight = 0
            self._half_open_successes = 0

    async def call[T](self, fn: Callable[[], Awaitable[T]]) -> T:
        """Execute async fn guarded by permission checks and outcome recording."""
        self.acquire_permission()
        try:
            result = await fn()
        except Exception as exc:
            self.record_failure(exc)
            raise
        self.record_success()
        return result


class CircuitBreakerRegistry:
    """Per-provider registry managing isolated CircuitBreaker instances."""

    def __init__(
        self,
        *,
        config: CircuitBreakerConfig | None = None,
        clock_fn: Callable[[], float] = time.monotonic,
    ) -> None:
        self._config = config or CircuitBreakerConfig()
        self._clock = clock_fn
        self._lock = threading.Lock()
        self._breakers: dict[str, CircuitBreaker] = {}

    def get(self, provider: str) -> CircuitBreaker:
        """Return or initialize the CircuitBreaker for provider."""
        with self._lock:
            if provider not in self._breakers:
                self._breakers[provider] = CircuitBreaker(
                    provider, config=self._config, clock_fn=self._clock
                )
            return self._breakers[provider]

    def snapshots(self) -> dict[str, CircuitBreakerSnapshot]:
        """Return status snapshots keyed by provider identifier."""
        with self._lock:
            items = list(self._breakers.items())
        return {name: brk.snapshot() for name, brk in items}

    def reset_all(self) -> None:
        """Reset all registered circuit breakers to closed."""
        with self._lock:
            for brk in self._breakers.values():
                brk.reset()


__all__ = [
    "CircuitBreaker",
    "CircuitBreakerConfig",
    "CircuitBreakerOpenError",
    "CircuitBreakerRegistry",
    "CircuitBreakerSnapshot",
    "CircuitState",
    "is_breaker_trip_error",
]
