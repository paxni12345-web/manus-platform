"""Unit tests for packages/llm/client.py."""

from __future__ import annotations

from decimal import Decimal

import pytest

from packages.config.model_catalog import ModelRole
from packages.contracts.llm import (
    LLMMessage,
    LLMRequest,
    LLMResponse,
    LLMRole,
    StopReason,
    TextBlock,
    Usage,
)
from packages.contracts.usage import UsageRecord
from packages.llm.base import StreamEventType
from packages.llm.circuit_breaker import CircuitBreakerConfig, CircuitBreakerRegistry
from packages.llm.client import LLMClient
from packages.llm.errors import LLMOverloadedError, LLMRateLimitedError
from packages.llm.fallback_chain import FallbackCandidate
from packages.llm.providers.mock import MockProvider
from packages.llm.rate_limiter import RateLimitConfig, RateLimiter
from packages.llm.registry import ProviderRegistry
from packages.llm.retry import RetryPolicy
from packages.observability.cost_tracker import BudgetExceededError, CostTracker


class _MemorySink:
    def __init__(self) -> None:
        self.items: list[UsageRecord] = []

    async def record_usage(self, record: UsageRecord) -> None:
        self.items.append(record)


def _req(text: str = "Summarize status") -> LLMRequest:
    return LLMRequest(
        model="claude-sonnet-4-6",
        system="System instructions.",
        messages=[LLMMessage(role=LLMRole.user, content=[TextBlock(text=text)])],
    )


@pytest.mark.unit
async def test_llm_client_chat_end_to_end_with_mock_provider_and_usage() -> None:
    """Executes routed chat() with cache planning, rate limiter, and usage sink."""
    mock_anth = MockProvider(
        [
            LLMResponse(
                content=[TextBlock(text="all systems green")],
                stop_reason=StopReason.end_turn,
                usage=Usage(tokens_in=500, tokens_out=100),
                model="claude-sonnet-4-6",
            )
        ]
    )
    registry = ProviderRegistry()
    registry.register_instance("anthropic", mock_anth)
    sink = _MemorySink()
    tracker = CostTracker(default_limit_usd=Decimal("1.00"))
    limiter = RateLimiter(default_config=RateLimitConfig(rpm=60, tpm=100_000))

    client = LLMClient(
        registry=registry,
        rate_limiter=limiter,
        usage_sink=sink,
        cost_tracker=tracker,
    )
    resp = await client.chat(
        _req(),
        role=ModelRole.executor,
        task_id="tsk_e2e",
        user_id="usr_e2e",
    )

    assert resp.content[0].text == "all systems green"  # type: ignore[union-attr]
    assert len(sink.items) == 1
    assert sink.items[0].task_id == "tsk_e2e"
    assert tracker.get_spent("tsk_e2e") > Decimal("0")
    assert len(client.last_attempts) == 1
    assert client.last_attempts[0].succeeded is True


@pytest.mark.unit
async def test_llm_client_chat_failover_and_open_breaker_skip() -> None:
    """Fails over on 429, opens breaker, and skips open primary on next call."""
    failing_anth = MockProvider(
        [
            LLMRateLimitedError("429 anthropic", provider="anthropic"),
            "should never be called while breaker open",
        ]
    )
    healthy_gem = MockProvider(
        [
            LLMResponse(
                content=[TextBlock(text="gemini #1")],
                stop_reason=StopReason.end_turn,
                usage=Usage(tokens_in=100, tokens_out=20),
                model="gemini-2.5-pro",
            ),
            LLMResponse(
                content=[TextBlock(text="gemini #2")],
                stop_reason=StopReason.end_turn,
                usage=Usage(tokens_in=100, tokens_out=20),
                model="gemini-2.5-pro",
            ),
        ]
    )
    registry = ProviderRegistry()
    registry.register_instance("anthropic", failing_anth)
    registry.register_instance("gemini", healthy_gem)

    breakers = CircuitBreakerRegistry(config=CircuitBreakerConfig(failure_threshold=1))
    client = LLMClient(
        registry=registry,
        circuit_breakers=breakers,
        retry_policy=RetryPolicy(max_attempts=1),
    )
    cands = [
        FallbackCandidate("anthropic", "claude-sonnet-4-6"),
        FallbackCandidate("gemini", "gemini-2.5-pro"),
    ]

    r1 = await client.chat(_req(), candidates=cands, task_id="tsk_fb")
    assert r1.content[0].text == "gemini #1"  # type: ignore[union-attr]
    assert len(failing_anth.calls) == 1
    assert client.last_attempts[0].succeeded is False
    assert client.last_attempts[0].skipped is False

    # Breaker for anthropic is now open -> skipped immediately on second call.
    r2 = await client.chat(_req(), candidates=cands, task_id="tsk_fb")
    assert r2.content[0].text == "gemini #2"  # type: ignore[union-attr]
    assert len(failing_anth.calls) == 1
    assert client.last_attempts[0].skipped is True


@pytest.mark.unit
async def test_llm_client_stream_and_pre_call_budget_guard() -> None:
    """stream() fails over pre-delta and records usage; exceeded budget blocks call."""
    bad_anth = MockProvider([LLMOverloadedError("503 down", provider="anthropic")])
    good_gem = MockProvider(
        [
            LLMResponse(
                content=[TextBlock(text="streamed answer")],
                stop_reason=StopReason.end_turn,
                usage=Usage(tokens_in=200, tokens_out=50),
                model="gemini-2.5-flash",
            )
        ],
        chunk_size=8,
    )
    registry = ProviderRegistry()
    registry.register_instance("anthropic", bad_anth)
    registry.register_instance("gemini", good_gem)

    sink = _MemorySink()
    tracker = CostTracker()
    tracker.register_task("tsk_budget", max_usd=Decimal("0.01"))
    client = LLMClient(
        registry=registry,
        retry_policy=RetryPolicy(max_attempts=1),
        usage_sink=sink,
        cost_tracker=tracker,
    )
    cands = [
        FallbackCandidate("anthropic", "claude-sonnet-4-6"),
        FallbackCandidate("gemini", "gemini-2.5-flash"),
    ]

    chunks = [
        ev.text
        async for ev in client.stream(_req(), candidates=cands, task_id="tsk_budget")
        if ev.type == StreamEventType.text_delta
    ]
    assert "".join(chunks) == "streamed answer"
    assert len(sink.items) == 1
    assert sink.items[0].model == "gemini-2.5-flash"

    # Exhaust budget -> pre-call guard raises before hitting providers.
    tracker.record_cost("tsk_budget", Decimal("0.05"))
    with pytest.raises(BudgetExceededError):
        await client.chat(_req(), candidates=cands, task_id="tsk_budget")
