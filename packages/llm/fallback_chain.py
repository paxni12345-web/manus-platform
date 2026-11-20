"""Ordered provider fallback chain integrating retry and circuit breakers.

Callers: packages/llm/client.py and chaos/resilience tests.
Constraints: Fails over on 429/5xx/timeout/open-breaker; never fails over on 400/422.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import AsyncIterator, Awaitable, Callable, Sequence
from dataclasses import dataclass

from packages.contracts.llm import LLMRequest, LLMResponse
from packages.llm.base import LLMProvider, StreamEvent, StreamEventType
from packages.llm.circuit_breaker import (
    CircuitBreaker,
    CircuitBreakerOpenError,
    CircuitBreakerRegistry,
)
from packages.llm.errors import (
    LLMAuthError,
    LLMBadRequestError,
    LLMContextTooLongError,
    LLMError,
    map_provider_error,
)
from packages.llm.registry import ProviderRegistry, get_default_registry
from packages.llm.retry import RetryPolicy, retry_async
from packages.observability.logging import get_logger

_LOG = get_logger("manus.llm.fallback")
type CallFn = Callable[[FallbackCandidate, LLMRequest], Awaitable[LLMResponse]]
type StreamFn = Callable[[FallbackCandidate, LLMRequest], AsyncIterator[StreamEvent]]


def is_fallback_eligible(exc: BaseException) -> bool:
    """Return True if failure warrants failing over to the next candidate model."""
    if isinstance(exc, LLMBadRequestError | LLMContextTooLongError | LLMAuthError):
        return False
    if isinstance(exc, CircuitBreakerOpenError):
        return True
    if isinstance(exc, LLMError):
        return bool(exc.retryable)
    return isinstance(exc, TimeoutError | ConnectionError | asyncio.TimeoutError)


@dataclass(frozen=True, slots=True)
class FallbackCandidate:
    """Single target provider and model identifier in a fallback sequence."""

    provider_name: str
    model_id: str
    provider: LLMProvider | None = None


@dataclass(frozen=True, slots=True)
class FallbackAttempt:
    """Diagnostic record of one attempted or skipped fallback candidate."""

    provider_name: str
    model_id: str
    succeeded: bool
    skipped: bool = False
    error_type: str | None = None
    error_message: str | None = None
    duration_ms: float = 0.0


@dataclass(frozen=True, slots=True)
class FallbackResult:
    """Completed LLMResponse paired with winning provider/model and attempt trace."""

    response: LLMResponse
    provider_name: str
    model_id: str
    attempts: tuple[FallbackAttempt, ...]


def _map_exc(exc: Exception, cand: FallbackCandidate) -> LLMError:
    if isinstance(exc, LLMError):
        return exc
    return map_provider_error(exc, provider=cand.provider_name, model=cand.model_id)


def _fail(
    c: FallbackCandidate, exc: Exception, skip: bool = False, t0: float = 0.0
) -> FallbackAttempt:
    ms = round((time.perf_counter() - t0) * 1000.0, 2) if t0 else 0.0
    return FallbackAttempt(
        c.provider_name, c.model_id, False, skip, type(exc).__name__, str(exc), ms
    )


class FallbackChain:
    """Executes primary -> secondary -> tertiary LLM calls with resilience hooks."""

    def __init__(
        self,
        *,
        registry: ProviderRegistry | None = None,
        circuit_breakers: CircuitBreakerRegistry | None = None,
        retry_policy: RetryPolicy | None = None,
    ) -> None:
        self._registry = registry or get_default_registry()
        self._breakers = circuit_breakers
        self._retry = retry_policy

    def _acquire_breaker(self, provider: str) -> CircuitBreaker | None:
        if self._breakers is None:
            return None
        brk = self._breakers.get(provider)
        brk.acquire_permission()
        return brk

    def _on_fail(
        self, brk: CircuitBreaker | None, c: FallbackCandidate, exc: Exception
    ) -> bool:
        if brk is not None:
            brk.record_failure(exc)
        eligible = is_fallback_eligible(exc)
        if eligible:
            _LOG.warning(
                "llm_fallback_advancing", model=c.model_id, error=type(exc).__name__
            )
        return eligible

    def _prep(
        self, req: LLMRequest, c: FallbackCandidate
    ) -> tuple[LLMProvider, LLMRequest]:
        if req.model != c.model_id:
            req = req.model_copy(update={"model": c.model_id})
        return c.provider or self._registry.get(c.provider_name), req

    async def _run_candidate(
        self, cand: FallbackCandidate, request: LLMRequest, call_fn: CallFn | None
    ) -> LLMResponse:
        prov, req = self._prep(request, cand)

        async def _once() -> LLMResponse:
            try:
                return await (call_fn(cand, req) if call_fn else prov.chat(req))
            except Exception as exc:
                raise _map_exc(exc, cand) from exc

        if self._retry is None:
            return await _once()
        p, m = cand.provider_name, cand.model_id
        return await retry_async(_once, policy=self._retry, provider=p, model=m)

    async def execute(
        self,
        request: LLMRequest,
        candidates: Sequence[FallbackCandidate],
        *,
        call_fn: CallFn | None = None,
    ) -> FallbackResult:
        """Invoke candidates in order, returning the first successful response."""
        if not candidates:
            raise ValueError("FallbackChain requires at least one candidate")
        attempts: list[FallbackAttempt] = []
        last_exc: Exception | None = None

        for cand in candidates:
            try:
                brk = self._acquire_breaker(cand.provider_name)
            except CircuitBreakerOpenError as exc:
                last_exc = exc
                attempts.append(_fail(cand, exc, skip=True))
                continue

            t0 = time.perf_counter()
            try:
                resp = await self._run_candidate(cand, request, call_fn)
            except Exception as exc:
                attempts.append(_fail(cand, exc, t0=t0))
                last_exc = exc
                if not self._on_fail(brk, cand, exc):
                    raise
                continue

            if brk is not None:
                brk.record_success()
            ms = round((time.perf_counter() - t0) * 1000.0, 2)
            attempts.append(
                FallbackAttempt(cand.provider_name, cand.model_id, True, duration_ms=ms)
            )
            return FallbackResult(
                resp, cand.provider_name, cand.model_id, tuple(attempts)
            )

        raise last_exc or RuntimeError("FallbackChain exhausted with no attempts")

    async def stream(
        self,
        request: LLMRequest,
        candidates: Sequence[FallbackCandidate],
        *,
        stream_fn: StreamFn | None = None,
    ) -> AsyncIterator[StreamEvent]:
        """Stream from candidates in order, failing over before first emitted delta."""
        if not candidates:
            raise ValueError("FallbackChain requires at least one candidate")
        last_exc: Exception | None = None

        for cand in candidates:
            try:
                brk = self._acquire_breaker(cand.provider_name)
            except CircuitBreakerOpenError as exc:
                last_exc = exc
                continue

            prov, req = self._prep(request, cand)
            emitted = False
            try:
                src = stream_fn(cand, req) if stream_fn else prov.stream(req)
                async for ev in src:
                    if ev.type == StreamEventType.error and not emitted:
                        raise _map_exc(
                            RuntimeError(ev.error_message or "Stream error"), cand
                        )
                    emitted = True
                    yield ev
            except Exception as exc:
                mapped = _map_exc(exc, cand)
                last_exc = mapped
                if emitted:
                    if brk is not None:
                        brk.record_failure(mapped)
                    raise mapped from exc
                if not self._on_fail(brk, cand, mapped):
                    raise mapped from exc
                continue

            if brk is not None:
                brk.record_success()
            return

        raise last_exc or RuntimeError("FallbackChain stream exhausted")


__all__ = [
    "FallbackAttempt",
    "FallbackCandidate",
    "FallbackChain",
    "FallbackResult",
    "is_fallback_eligible",
]
