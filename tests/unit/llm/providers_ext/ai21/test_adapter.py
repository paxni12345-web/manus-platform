"""Offline unit tests for Ai21Provider using respx and fixtures."""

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
from packages.llm.providers_ext.ai21.adapter import Ai21Provider

_FIXTURES = Path("packages/llm/providers_ext/ai21/fixtures/responses.json")


def _load_fixtures() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(_FIXTURES.read_text(encoding="utf-8"))
    return data


def _req() -> LLMRequest:
    return LLMRequest(
        model="jamba-large-1.6",
        messages=[LLMMessage(role=LLMRole.user, content=[TextBlock(text="hello")])],
    )


def test_ai21_implements_protocol() -> None:
    """Adapter satisfies LLMProvider protocol."""
    provider = Ai21Provider(api_key="test-key")
    assert isinstance(provider, LLMProvider)
    assert provider.name == "ai21"


@respx.mock
async def test_ai21_chat_stream_and_rate_limit() -> None:
    """Chat, SSE streaming, and 429 rate-limit error mapping work offline."""
    fixtures = _load_fixtures()
    respx.post("https://api.ai21.com/studio/v1/chat/completions").mock(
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
    provider = Ai21Provider(api_key="test-key")
    res = await provider.chat(_req())
    assert res.stop_reason == StopReason.end_turn
    assert isinstance(res.content[0], TextBlock)
    assert res.content[0].text == "AI21 ok."

    events = [ev async for ev in provider.stream(_req())]
    assert (
        "".join(e.text for e in events if e.type == StreamEventType.text_delta)
        == "Hello AI21"
    )

    with pytest.raises(LLMRateLimitedError) as exc_info:
        await provider.chat(_req())
    assert exc_info.value.retry_after == 9.0
