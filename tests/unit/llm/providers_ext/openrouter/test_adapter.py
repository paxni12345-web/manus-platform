"""Offline unit tests for OpenRouterProvider using respx and fixture payloads."""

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
from packages.llm.errors import LLMAuthError
from packages.llm.providers_ext.openrouter.adapter import OpenRouterProvider

_FIXTURES = Path("packages/llm/providers_ext/openrouter/fixtures/responses.json")


def _load_fixtures() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(_FIXTURES.read_text(encoding="utf-8"))
    return data


def _req() -> LLMRequest:
    return LLMRequest(
        model="anthropic/claude-3.5-sonnet",
        messages=[LLMMessage(role=LLMRole.user, content=[TextBlock(text="hello")])],
    )


def test_openrouter_implements_protocol() -> None:
    provider = OpenRouterProvider(
        api_key="sk-or-test",
        app_referer="https://manus.local",
        app_title="Manus",
    )
    assert isinstance(provider, LLMProvider)
    assert provider.name == "openrouter"
    assert provider.capabilities.max_context_tokens == 200_000


@respx.mock
async def test_openrouter_chat_headers_and_tool_call() -> None:
    fixtures = _load_fixtures()
    route = respx.post("https://openrouter.ai/api/v1/chat/completions").mock(
        side_effect=[
            httpx.Response(200, json=fixtures["chat_text"]),
            httpx.Response(200, json=fixtures["chat_tool_call"]),
        ]
    )
    provider = OpenRouterProvider(
        api_key="sk-or-test",
        app_referer="https://manus.local",
        app_title="Manus",
    )
    r1 = await provider.chat(_req())
    assert r1.stop_reason == StopReason.end_turn
    sent_headers = route.calls[0].request.headers
    assert sent_headers["http-referer"] == "https://manus.local"
    assert sent_headers["x-title"] == "Manus"

    r2 = await provider.chat(_req())
    assert r2.stop_reason == StopReason.tool_use
    assert isinstance(r2.content[0], ToolUseBlock)
    assert r2.content[0].name == "search_docs"


@respx.mock
async def test_openrouter_stream_and_auth_error() -> None:
    fixtures = _load_fixtures()
    respx.post("https://openrouter.ai/api/v1/chat/completions").mock(
        side_effect=[
            httpx.Response(
                200,
                content=fixtures["stream_sse"].encode("utf-8"),
                headers={"content-type": "text/event-stream"},
            ),
            httpx.Response(401, json=fixtures["error_auth"]),
        ]
    )
    provider = OpenRouterProvider(api_key="sk-or-test")
    events = [ev async for ev in provider.stream(_req())]
    texts = [ev.text for ev in events if ev.type == StreamEventType.text_delta]
    assert "".join(texts) == "OpenRouter"

    with pytest.raises(LLMAuthError):
        await provider.chat(_req())
