"""Chaos tests for LLM provider 429/5xx outages, circuit breakers, and failover.

Callers: Pytest chaos suite (`pytest -m chaos tests/chaos`).
Constraints: Offline mock providers; tests retry, breaker open/half-open, and fallback.
"""

from __future__ import annotations

from typing import Any, cast

import pytest

from packages.contracts.llm import (
    LLMMessage,
    LLMRequest,
    LLMResponse,
    LLMRole,
    StopReason,
    TextBlock,
    Usage,
)
from packages.llm.circuit_breaker import (
    CircuitBreakerConfig,
    CircuitBreakerRegistry,
    CircuitState,
)
from packages.llm.errors import LLMBadRequestError, LLMOverloadedError, LLMTimeoutError
from packages.llm.fallback_chain import FallbackCandidate, FallbackChain
from packages.llm.retry import RetryPolicy


def _make_request(model: str = "claude-sonnet") -> LLMRequest:
    return LLMRequest(
        model=model,
        messages=[LLMMessage(role=LLMRole.user, content=[TextBlock(text="hello")])],
    )


def _make_response(model: str, text: str = "ok") -> LLMResponse:
    return LLMResponse(
        content=[TextBlock(text=text)],
        stop_reason=StopReason.end_turn,
        usage=Usage(tokens_in=10, tokens_out=5),
        model=model,
    )


@pytest.mark.chaos
@pytest.mark.asyncio
async def test_llm_outage_trips_circuit_breaker_and_fails_over_to_secondary() -> None:
    now_holder = [100.0]
    breakers = CircuitBreakerRegistry(
        config=CircuitBreakerConfig(
            failure_threshold=2,
            recovery_timeout_seconds=15.0,
            half_open_max_calls=1,
            success_threshold=1,
        ),
        clock_fn=lambda: now_holder[0],
    )
    retry = RetryPolicy(
        max_attempts=2,
        base_delay_seconds=0.0,
        max_delay_seconds=0.01,
        jitter_ratio=0.0,
    )
    chain = FallbackChain(circuit_breakers=breakers, retry_policy=retry)
    candidates = [
        FallbackCandidate(
            provider_name="anthropic",
            model_id="claude-sonnet",
            provider=cast(Any, object()),
        ),
        FallbackCandidate(
            provider_name="openai",
            model_id="gpt-5",
            provider=cast(Any, object()),
        ),
    ]
    calls: list[str] = []

    async def _call(cand: FallbackCandidate, req: LLMRequest) -> LLMResponse:
        calls.append(cand.provider_name)
        if cand.provider_name == "anthropic":
            raise LLMOverloadedError("503 upstream overloaded", provider="anthropic")
        return _make_response(req.model, "secondary-ok")

    res1 = await chain.execute(_make_request(), candidates, call_fn=_call)
    res2 = await chain.execute(_make_request(), candidates, call_fn=_call)
    assert res1.provider_name == "openai"
    assert res2.provider_name == "openai"
    assert breakers.get("anthropic").state == CircuitState.open

    # With breaker open, third call skips anthropic with zero wasted upstream attempts.
    calls_before = len(calls)
    res3 = await chain.execute(_make_request(), candidates, call_fn=_call)
    assert res3.provider_name == "openai"
    assert res3.attempts[0].skipped is True
    assert calls[calls_before:] == ["openai"]

    # After cooldown elapses, half-open trial succeeds and closes the circuit again.
    now_holder[0] += 16.0
    assert breakers.get("anthropic").state == CircuitState.half_open

    async def _recovered(cand: FallbackCandidate, req: LLMRequest) -> LLMResponse:
        return _make_response(req.model, f"recovered-{cand.provider_name}")

    res4 = await chain.execute(_make_request(), candidates, call_fn=_recovered)
    assert res4.provider_name == "anthropic"
    assert breakers.get("anthropic").state == CircuitState.closed


@pytest.mark.chaos
@pytest.mark.asyncio
async def test_llm_total_outage_fails_gracefully_and_400_never_fails_over() -> None:
    breakers = CircuitBreakerRegistry(
        config=CircuitBreakerConfig(failure_threshold=2, recovery_timeout_seconds=10.0)
    )
    chain = FallbackChain(circuit_breakers=breakers)
    candidates = [
        FallbackCandidate(
            provider_name="anthropic",
            model_id="claude-sonnet",
            provider=cast(Any, object()),
        ),
        FallbackCandidate(
            provider_name="openai",
            model_id="gpt-5",
            provider=cast(Any, object()),
        ),
    ]

    async def _all_down(cand: FallbackCandidate, _req: LLMRequest) -> LLMResponse:
        if cand.provider_name == "anthropic":
            raise LLMTimeoutError("primary timeout", provider="anthropic")
        raise LLMOverloadedError("secondary 503", provider="openai")

    with pytest.raises(LLMOverloadedError, match="secondary 503"):
        await chain.execute(_make_request(), candidates, call_fn=_all_down)

    async def _bad_payload(cand: FallbackCandidate, _req: LLMRequest) -> LLMResponse:
        raise LLMBadRequestError("invalid schema", provider=cand.provider_name)

    with pytest.raises(LLMBadRequestError, match="invalid schema"):
        await chain.execute(_make_request(), candidates, call_fn=_bad_payload)
    # 4xx caller errors must not poison circuit health.
    assert breakers.get("anthropic").snapshot().failure_count == 1
