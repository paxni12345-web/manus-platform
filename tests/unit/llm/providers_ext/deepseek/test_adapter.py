"""Offline unit tests for DeepseekProvider using respx and fixtures."""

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
from packages.llm.providers_ext.deepseek.adapter import DeepseekProvider

_FIXTURES = Path("packages/llm/providers_ext/deepseek/fixtures/responses.json")


def _load_fixtures() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(_FIXTURES.read_text(encoding="utf-8"))
    return data


def _req() -> LLMRequest:
    return LLMRequest(
        model="deepseek-chat",
        messages=[LLMMessage(role=LLMRole.user, content=[TextBlock(text="hello")])],
    )


def test_deepseek_implements_protocol() -> None:
    """Adapter satisfies LLMProvider protocol."""
    provider = DeepseekProvider(api_key="test-key")
    assert isinstance(provider, LLMProvider)
    assert provider.name == "deepseek"


@respx.mock
async def test_deepseek_chat_stream_and_rate_limit() -> None:
    """Chat, SSE streaming, and 429 rate-limit error mapping work offline."""
    fixtures = _load_fixtures()
    respx.post("https://api.deepseek.com/v1/chat/completions").mock(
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
    provider = DeepseekProvider(api_key="test-key")
    res = await provider.chat(_req())
    assert res.stop_reason == StopReason.end_turn
    assert isinstance(res.content[0], TextBlock)
    assert res.content[0].text == "DeepSeek ok."

    events = [ev async for ev in provider.stream(_req())]
    assert (
        "".join(e.text for e in events if e.type == StreamEventType.text_delta)
        == "Hello DeepSeek"
    )

    with pytest.raises(LLMRateLimitedError) as exc_info:
        await provider.chat(_req())
    assert exc_info.value.retry_after == 9.0
