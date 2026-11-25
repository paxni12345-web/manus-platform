"""Offline unit tests for OllamaProvider using respx and fixtures."""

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
)
from packages.llm.base import LLMProvider, StreamEventType
from packages.llm.errors import LLMRateLimitedError
from packages.llm.providers_ext.ollama.adapter import OllamaProvider

_FIXTURES = Path("packages/llm/providers_ext/ollama/fixtures/responses.json")


def _load_fixtures() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(_FIXTURES.read_text(encoding="utf-8"))
    return data


def _req() -> LLMRequest:
    return LLMRequest(
        model="llama3.2",
        messages=[LLMMessage(role=LLMRole.user, content=[TextBlock(text="hello")])],
    )


def test_ollama_implements_protocol() -> None:
    """Adapter satisfies LLMProvider protocol."""
    provider = OllamaProvider(api_key="test-key")
    assert isinstance(provider, LLMProvider)
    assert provider.name == "ollama"


@respx.mock
async def test_ollama_chat_stream_and_rate_limit() -> None:
    """Chat, SSE streaming, and 429 rate-limit error mapping work offline."""
    fixtures = _load_fixtures()
    respx.post("http://localhost:11434/v1/chat/completions").mock(
        side_effect=[
            httpx.Response(200, json=fixtures["chat_text"]),
            httpx.Response(
                200,
                content=fixtures["stream_sse"].encode("utf-8"),
                headers={"content-type": "text/event-stream"},
            ),
            httpx.Response(
                429,
                json=fixtures["error_rate_limit"],
                headers={"Retry-After": "9"},
            ),
        ]
    )
    provider = OllamaProvider(api_key="test-key")
    res = await provider.chat(_req())
    assert res.stop_reason == StopReason.end_turn
    assert isinstance(res.content[0], TextBlock)
    assert res.content[0].text == "Ollama ok."

    events = [ev async for ev in provider.stream(_req())]
    assert (
        "".join(e.text for e in events if e.type == StreamEventType.text_delta)
        == "Hello Ollama"
    )

    with pytest.raises(LLMRateLimitedError) as exc_info:
        await provider.chat(_req())
    assert exc_info.value.retry_after == 9.0
