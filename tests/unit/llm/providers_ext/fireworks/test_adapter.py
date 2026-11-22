"""Offline unit tests for FireworksProvider using respx and fixture payloads."""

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
from packages.llm.errors import LLMOverloadedError
from packages.llm.providers_ext.fireworks.adapter import FireworksProvider

_FIXTURES = Path("packages/llm/providers_ext/fireworks/fixtures/responses.json")


def _load_fixtures() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(_FIXTURES.read_text(encoding="utf-8"))
    return data


def _req() -> LLMRequest:
    return LLMRequest(
        model="accounts/fireworks/models/llama-v3p3-70b-instruct",
        messages=[LLMMessage(role=LLMRole.user, content=[TextBlock(text="hello")])],
    )


def test_fireworks_implements_protocol() -> None:
    provider = FireworksProvider(api_key="fw-test-key")
    assert isinstance(provider, LLMProvider)
    assert provider.name == "fireworks"
    assert provider.capabilities.supports_prompt_cache is True


@respx.mock
async def test_fireworks_chat_and_tool_call() -> None:
    fixtures = _load_fixtures()
    respx.post("https://api.fireworks.ai/inference/v1/chat/completions").mock(
        side_effect=[
            httpx.Response(200, json=fixtures["chat_text"]),
            httpx.Response(200, json=fixtures["chat_tool_call"]),
        ]
    )
    provider = FireworksProvider(api_key="fw-test-key")
    r1 = await provider.chat(_req())
    assert r1.stop_reason == StopReason.end_turn
    assert isinstance(r1.content[0], TextBlock)
    assert r1.content[0].text == "Fireworks response ok."

    r2 = await provider.chat(_req())
    assert r2.stop_reason == StopReason.tool_use
    assert isinstance(r2.content[0], ToolUseBlock)
    assert r2.content[0].name == "run_calc"


@respx.mock
async def test_fireworks_stream_and_503() -> None:
    fixtures = _load_fixtures()
    respx.post("https://api.fireworks.ai/inference/v1/chat/completions").mock(
        side_effect=[
            httpx.Response(
                200,
                content=fixtures["stream_sse"].encode("utf-8"),
                headers={"content-type": "text/event-stream"},
            ),
            httpx.Response(503, json=fixtures["error_overloaded"]),
        ]
    )
    provider = FireworksProvider(api_key="fw-test-key")
    events = [ev async for ev in provider.stream(_req())]
    texts = [ev.text for ev in events if ev.type == StreamEventType.text_delta]
    assert "".join(texts) == "Fireworks"

    with pytest.raises(LLMOverloadedError):
        await provider.chat(_req())
