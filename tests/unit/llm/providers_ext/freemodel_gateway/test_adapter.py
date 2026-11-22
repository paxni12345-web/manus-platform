"""Offline unit tests for FreeModelGatewayProvider breaker, cache, and backup."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx
import respx

from packages.contracts.llm import LLMMessage, LLMRequest, LLMRole, TextBlock
from packages.llm.base import LLMProvider, StreamEventType
from packages.llm.circuit_breaker import CircuitState
from packages.llm.providers_ext.freemodel_gateway.adapter import (
    FreeModelGatewayProvider,
)

_FIXTURES = Path("packages/llm/providers_ext/freemodel_gateway/fixtures/responses.json")


def _load_fixtures() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(_FIXTURES.read_text(encoding="utf-8"))
    return data


def _req(text: str = "hello", *, temp: float = 0.0) -> LLMRequest:
    return LLMRequest(
        model="free/llama-3.3-70b",
        messages=[LLMMessage(role=LLMRole.user, content=[TextBlock(text=text)])],
        temperature=temp,
    )


def test_freemodel_implements_protocol() -> None:
    provider = FreeModelGatewayProvider(api_key="fm-key", backup_api_key="or-key")
    assert isinstance(provider, LLMProvider)
    assert provider.name == "freemodel_gateway"
    assert provider.circuit_breaker.config.failure_threshold == 2


@respx.mock
async def test_freemodel_caches_deterministic_responses() -> None:
    fixtures = _load_fixtures()
    route = respx.post("https://gateway.freemodel.local/v1/chat/completions").mock(
        return_value=httpx.Response(200, json=fixtures["chat_text"])
    )
    now = 100.0
    provider = FreeModelGatewayProvider(
        api_key="fm-key",
        cache_ttl_seconds=60.0,
        clock_fn=lambda: now,
    )
    r1 = await provider.chat(_req("same prompt"))
    r2 = await provider.chat(_req("same prompt"))
    assert r1 == r2
    assert route.call_count == 1


@respx.mock
async def test_freemodel_opens_breaker_and_falls_back_to_openrouter() -> None:
    fixtures = _load_fixtures()
    primary_route = respx.post(
        "https://gateway.freemodel.local/v1/chat/completions"
    ).mock(return_value=httpx.Response(429, json=fixtures["error_quota"]))
    backup_route = respx.post("https://openrouter.ai/api/v1/chat/completions").mock(
        return_value=httpx.Response(200, json=fixtures["backup_chat_text"])
    )
    provider = FreeModelGatewayProvider(
        api_key="fm-key",
        backup_api_key="or-key",
        cache_ttl_seconds=0.0,
    )
    r1 = await provider.chat(_req("q1"))
    r2 = await provider.chat(_req("q2"))
    assert isinstance(r1.content[0], TextBlock)
    assert r1.content[0].text == "OpenRouter backup ok."
    assert r2.model == "meta-llama/llama-3.3-70b-instruct:free"
    assert provider.circuit_breaker.state == CircuitState.open

    # Third call bypasses primary completely while circuit is open
    await provider.chat(_req("q3"))
    assert primary_route.call_count == 2
    assert backup_route.call_count == 3


@respx.mock
async def test_freemodel_stream() -> None:
    fixtures = _load_fixtures()
    respx.post("https://gateway.freemodel.local/v1/chat/completions").mock(
        return_value=httpx.Response(
            200,
            content=fixtures["stream_sse"].encode("utf-8"),
            headers={"content-type": "text/event-stream"},
        )
    )
    provider = FreeModelGatewayProvider(api_key="fm-key")
    events = [ev async for ev in provider.stream(_req())]
    texts = [ev.text for ev in events if ev.type == StreamEventType.text_delta]
    assert "".join(texts) == "FreeModel"
