"""Unit tests for packages/llm/fallback_chain.py."""

from __future__ import annotations

from collections.abc import AsyncIterator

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
from packages.llm.base import StreamEvent, StreamEventType
from packages.llm.circuit_breaker import (
    CircuitBreakerConfig,
    CircuitBreakerRegistry,
)
from packages.llm.errors import (
    LLMAuthError,
    LLMBadRequestError,
    LLMContextTooLongError,
    LLMOverloadedError,
    LLMRateLimitedError,
    LLMTimeoutError,
)
from packages.llm.fallback_chain import (
    FallbackCandidate,
    FallbackChain,
    is_fallback_eligible,
)
from packages.llm.providers.mock import MockProvider


def _make_request(model: str = "claude-sonnet-4-6") -> LLMRequest:
    return LLMRequest(
        model=model,
        messages=[LLMMessage(role=LLMRole.user, content=[TextBlock(text="hello")])],
    )


@pytest.mark.unit
def test_is_fallback_eligible_rules() -> None:
    """429/5xx/timeout trigger fallback; 400/401/context-too-long do not."""
    assert is_fallback_eligible(LLMRateLimitedError()) is True
    assert is_fallback_eligible(LLMOverloadedError()) is True
    assert is_fallback_eligible(LLMTimeoutError()) is True
    assert is_fallback_eligible(TimeoutError("timeout")) is True

    assert is_fallback_eligible(LLMBadRequestError(status_code=400)) is False
    assert is_fallback_eligible(LLMContextTooLongError()) is False
    assert is_fallback_eligible(LLMAuthError()) is False


@pytest.mark.unit
async def test_fallback_chain_failover_primary_to_secondary_to_tertiary() -> None:
    """Fails over on 429 and timeout from primary -> secondary -> tertiary."""
    primary = MockProvider([LLMRateLimitedError("429", provider="anthropic")])
    secondary = MockProvider([LLMTimeoutError("timeout", provider="gemini")])
    tertiary = MockProvider(
        [
            LLMResponse(
                content=[TextBlock(text="tertiary ok")],
                stop_reason=StopReason.end_turn,
                usage=Usage(tokens_in=5, tokens_out=4),
                model="gpt-4o",
            )
        ]
    )

    chain = FallbackChain()
    result = await chain.execute(
        _make_request(),
        [
            FallbackCandidate("anthropic", "claude-sonnet-4-6", provider=primary),
            FallbackCandidate("gemini", "gemini-2.5-pro", provider=secondary),
            FallbackCandidate("openai-compat", "gpt-4o", provider=tertiary),
        ],
    )

    assert result.provider_name == "openai-compat"
    assert result.model_id == "gpt-4o"
    assert result.response.content[0].text == "tertiary ok"  # type: ignore[union-attr]
    assert len(result.attempts) == 3
    assert [a.succeeded for a in result.attempts] == [False, False, True]
    assert secondary.calls[0].model == "gemini-2.5-pro"


@pytest.mark.unit
async def test_fallback_chain_does_not_failover_on_bad_request() -> None:
    """BadRequest (400/422) stops immediately without invoking secondary candidates."""
    primary = MockProvider([LLMBadRequestError("bad schema", status_code=400)])
    secondary = MockProvider(["should not run"])

    chain = FallbackChain()
    with pytest.raises(LLMBadRequestError):
        await chain.execute(
            _make_request(),
            [
                FallbackCandidate("anthropic", "claude-sonnet-4-6", provider=primary),
                FallbackCandidate("gemini", "gemini-2.5-pro", provider=secondary),
            ],
        )

    assert len(primary.calls) == 1
    assert len(secondary.calls) == 0


@pytest.mark.unit
async def test_fallback_chain_skips_open_circuit_breaker() -> None:
    """Open breaker skips primary without calling provider and succeeds on secondary."""
    breakers = CircuitBreakerRegistry(config=CircuitBreakerConfig(failure_threshold=1))
    breakers.get("anthropic").record_failure(LLMOverloadedError())

    primary = MockProvider(["should be skipped"])
    secondary = MockProvider(["backup ok"])

    chain = FallbackChain(circuit_breakers=breakers)
    result = await chain.execute(
        _make_request(),
        [
            FallbackCandidate("anthropic", "claude-sonnet-4-6", provider=primary),
            FallbackCandidate("gemini", "gemini-2.5-flash", provider=secondary),
        ],
    )

    assert len(primary.calls) == 0
    assert result.provider_name == "gemini"
    assert result.attempts[0].skipped is True
    assert result.attempts[1].succeeded is True


@pytest.mark.unit
async def test_fallback_chain_stream_failover_before_vs_after_delta() -> None:
    """Streams fail over before first delta, but abort once partial delta emitted."""
    cands = [
        FallbackCandidate("anthropic", "claude-sonnet-4-6", provider=MockProvider()),
        FallbackCandidate("gemini", "gemini-2.5-flash", provider=MockProvider()),
    ]

    async def _pre_delta_fail(
        cand: FallbackCandidate, _req: LLMRequest
    ) -> AsyncIterator[StreamEvent]:
        if cand.provider_name == "anthropic":
            yield StreamEvent(
                type=StreamEventType.error, error_message="503 overloaded"
            )
            return
        yield StreamEvent(type=StreamEventType.text_delta, text="recovered")
        yield StreamEvent(
            type=StreamEventType.message_stop, stop_reason=StopReason.end_turn
        )

    chain = FallbackChain()
    events = [
        ev
        async for ev in chain.stream(_make_request(), cands, stream_fn=_pre_delta_fail)
    ]
    assert [e.text for e in events if e.type == StreamEventType.text_delta] == [
        "recovered"
    ]

    async def _mid_stream_fail(
        _cand: FallbackCandidate, _req: LLMRequest
    ) -> AsyncIterator[StreamEvent]:
        yield StreamEvent(type=StreamEventType.text_delta, text="partial")
        raise LLMOverloadedError("mid-stream disconnect")

    seen: list[str] = []
    with pytest.raises(LLMOverloadedError):
        async for ev in chain.stream(
            _make_request(), cands, stream_fn=_mid_stream_fail
        ):
            if ev.text:
                seen.append(ev.text)
    assert seen == ["partial"]
