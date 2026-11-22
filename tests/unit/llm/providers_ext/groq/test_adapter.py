"""Offline unit tests for GroqProvider using respx and fixture payloads."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx

from packages.contracts.llm import (
    LLMMessage,
    LLMRequest,
    LLMRole,
    StopReason,
    TextBlock,
    ToolUseBlock,
)
from packages.llm.base import LLMProvider, StreamEventType
from packages.llm.errors import LLMRateLimitedError
from packages.llm.providers_ext.groq.adapter import GroqProvider

_FIXTURES = Path("packages/llm/providers_ext/groq/fixtures/responses.json")


def _load_fixtures() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(_FIXTURES.read_text(encoding="utf-8"))
    return data


def _req(model: str = "llama-3.3-70b-versatile") -> LLMRequest:
    return LLMRequest(
        model=model,
        messages=[LLMMessage(role=LLMRole.user, content=[TextBlock(text="hello")])],
    )


def test_groq_implements_protocol() -> None:
    provider = GroqProvider(api_key="gsk-test-key")
    assert isinstance(provider, LLMProvider)
    assert provider.name == "groq"
    assert provider.capabilities.supports_tools is True


@respx.mock
async def test_groq_chat_and_tool_call() -> None:
    fixtures = _load_fixtures()
    route = respx.post("https://api.groq.com/openai/v1/chat/completions").mock(
        side_effect=[
            httpx.Response(200, json=fixtures["chat_text"]),
            httpx.Response(200, json=fixtures["chat_tool_call"]),
        ]
    )
    provider = GroqProvider(api_key="gsk-test-key")
    r1 = await provider.chat(_req())
    assert r1.stop_reason == StopReason.end_turn
    assert isinstance(r1.content[0], TextBlock)
    assert r1.content[0].text == "Groq response ok."

    r2 = await provider.chat(_req())
    assert r2.stop_reason == StopReason.tool_use
    assert isinstance(r2.content[0], ToolUseBlock)
    assert r2.content[0].name == "lookup_weather"
    assert route.call_count == 2


@respx.mock
async def test_groq_stream_and_rate_limit() -> None:
    fixtures = _load_fixtures()
    respx.post("https://api.groq.com/openai/v1/chat/completions").mock(
        side_effect=[
            httpx.Response(
                200,
                content=fixtures["stream_sse"].encode("utf-8"),
                headers={"content-type": "text/event-stream"},
            ),
            httpx.Response(
                429,
                json=fixtures["error_rate_limit"],
                headers={"Retry-After": "12"},
            ),
        ]
    )
    provider = GroqProvider(api_key="gsk-test-key")
    events = [ev async for ev in provider.stream(_req())]
    texts = [ev.text for ev in events if ev.type == StreamEventType.text_delta]
    assert "".join(texts) == "Hello Groq"
    assert events[-1].type == StreamEventType.message_stop

    with pytest.raises(LLMRateLimitedError) as exc_info:
        await provider.chat(_req())
    assert exc_info.value.retry_after == 12.0
