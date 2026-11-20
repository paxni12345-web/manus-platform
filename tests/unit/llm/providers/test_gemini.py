"""Unit tests for packages/llm/providers/gemini.py using MockTransport."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

import httpx2
import pytest
from google import genai
from google.genai import types as genai_types

from packages.config.settings import Settings
from packages.contracts.llm import (
    LLMMessage,
    LLMRequest,
    LLMRole,
    StopReason,
    TextBlock,
    ToolUseBlock,
)
from packages.contracts.tool import ToolSpec
from packages.llm.base import StreamEventType
from packages.llm.errors import LLMOverloadedError, LLMRateLimitedError
from packages.llm.providers.gemini import GeminiProvider, iter_gemini_stream
from packages.llm.streaming import collect_stream


def _req() -> LLMRequest:
    return LLMRequest(
        model="gemini-2.5-pro",
        system="Be concise.",
        messages=[LLMMessage(role=LLMRole.user, content=[TextBlock(text="Run check")])],
        tools=[
            ToolSpec(
                name="lookup",
                description="Lookup key",
                json_schema={"type": "object", "properties": {"k": {"type": "string"}}},
            )
        ],
    )


@pytest.mark.unit
async def test_gemini_provider_chat_stream_and_count_tokens() -> None:
    """Executes chat, SSE streaming, and count_tokens over MockTransport."""
    seen_bodies: list[dict[str, Any]] = []

    async def _handler(request: httpx2.Request) -> httpx2.Response:
        url = str(request.url)
        body = json.loads(request.content.decode("utf-8"))
        seen_bodies.append({"url": url, "body": body})
        if ":countTokens" in url:
            return httpx2.Response(200, json={"totalTokens": 55})
        if ":streamGenerateContent" in url:
            sse = (
                'data: {"candidates":[{"content":{"role":"model",'
                '"parts":[{"text":"Hel"}]}}]}\n\n'
                'data: {"candidates":[{"finishReason":"STOP","content":{"role":"model",'
                '"parts":[{"text":"lo"}]}}],"usageMetadata":'
                '{"promptTokenCount":9,"candidatesTokenCount":2}}\n\n'
            )
            return httpx2.Response(
                200,
                headers={"content-type": "text/event-stream"},
                content=sse.encode("utf-8"),
            )
        return httpx2.Response(
            200,
            json={
                "responseId": "gem_1",
                "modelVersion": "gemini-2.5-pro",
                "usageMetadata": {"promptTokenCount": 20, "candidatesTokenCount": 8},
                "candidates": [
                    {
                        "finishReason": "STOP",
                        "content": {
                            "role": "model",
                            "parts": [
                                {"thought": True, "text": "hidden thought"},
                                {
                                    "functionCall": {
                                        "id": "fc_1",
                                        "name": "lookup",
                                        "args": {"k": "status"},
                                    }
                                },
                            ],
                        },
                    }
                ],
            },
        )

    async with httpx2.AsyncClient(transport=httpx2.MockTransport(_handler)) as http_cli:
        client = genai.Client(
            api_key="AIzaTestKey",
            http_options=genai_types.HttpOptions(httpx_async_client=http_cli),
        )
        provider = GeminiProvider(client=client)
        assert provider.name == "gemini"
        assert provider.capabilities.max_context_tokens == 1_048_576

        resp = await provider.chat(_req())
        assert resp.stop_reason == StopReason.tool_use
        assert resp.usage.tokens_in == 20
        assert resp.content == [
            ToolUseBlock(id="fc_1", name="lookup", input={"k": "status"})
        ]

        streamed = await collect_stream(provider.stream(_req()))
        assert streamed.content == [TextBlock(text="Hello")]
        assert streamed.usage.tokens_in == 9

        assert await provider.count_tokens(_req()) == 55


@pytest.mark.unit
async def test_gemini_provider_errors_and_stream_tool_normalization(
    test_settings: Settings,
) -> None:
    """Maps 429/503 HTTP errors, normalizes tool stream chunks, reads settings."""
    assert GeminiProvider.from_settings(test_settings).name == "gemini"

    async def _raw_chunks() -> AsyncIterator[dict[str, Any]]:
        yield {
            "model_version": "gemini-2.5-pro",
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {"thought": True, "text": "skip"},
                            {
                                "function_call": {
                                    "id": "g1",
                                    "name": "ping",
                                    "args": {"a": 1},
                                }
                            },
                        ]
                    },
                    "finish_reason": "STOP",
                }
            ],
        }

    evs = [e async for e in iter_gemini_stream(_raw_chunks(), model="gemini-2.5-pro")]
    assert evs[0].type == StreamEventType.tool_call_start
    assert evs[0].tool_name == "ping"
    assert evs[-1].type == StreamEventType.message_stop
    assert evs[-1].stop_reason == StopReason.tool_use

    for status, g_status, err_cls in [
        (429, "RESOURCE_EXHAUSTED", LLMRateLimitedError),
        (503, "UNAVAILABLE", LLMOverloadedError),
    ]:

        async def _err_handler(
            _request: httpx2.Request, code: int = status, gs: str = g_status
        ) -> httpx2.Response:
            return httpx2.Response(
                code,
                json={
                    "error": {
                        "code": code,
                        "message": "err",
                        "status": gs,
                    }
                },
            )

        async with httpx2.AsyncClient(
            transport=httpx2.MockTransport(_err_handler)
        ) as http_cli:
            client = genai.Client(
                api_key="AIzaTestKey",
                http_options=genai_types.HttpOptions(httpx_async_client=http_cli),
            )
            prov = GeminiProvider(client=client)
            with pytest.raises(err_cls):
                await prov.chat(_req())
