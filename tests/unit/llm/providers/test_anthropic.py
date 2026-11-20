"""Unit tests for packages/llm/providers/anthropic.py using MockTransport."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

import anthropic
import httpx2
import pytest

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
from packages.llm.errors import (
    LLMAuthError,
    LLMBadRequestError,
    LLMRateLimitedError,
)
from packages.llm.providers.anthropic import AnthropicProvider, iter_anthropic_stream
from packages.llm.streaming import collect_stream


def _req() -> LLMRequest:
    return LLMRequest(
        model="claude-sonnet-4-6",
        system="System prompt.",
        messages=[
            LLMMessage(role=LLMRole.user, content=[TextBlock(text="Check status")])
        ],
        tools=[
            ToolSpec(
                name="read_file",
                description="Read a file",
                json_schema={
                    "type": "object",
                    "properties": {"path": {"type": "string"}},
                },
            )
        ],
    )


@pytest.mark.unit
async def test_anthropic_provider_chat_stream_and_count_tokens() -> None:
    """Executes chat, SSE streaming, and token counting against MockTransport."""
    captured: list[dict[str, Any]] = []

    async def _handler(request: httpx2.Request) -> httpx2.Response:
        body = json.loads(request.content.decode("utf-8"))
        captured.append({"url": str(request.url), "body": body})
        if str(request.url).endswith("/count_tokens"):
            return httpx2.Response(200, json={"input_tokens": 77})
        if body.get("stream"):
            sse = (
                'event: message_start\ndata: {"type":"message_start","message":'
                '{"id":"msg_s1","type":"message","role":"assistant","content":[],'
                '"model":"claude-sonnet-4-6","stop_reason":null,'
                '"usage":{"input_tokens":18,"output_tokens":0,"cache_read_input_tokens":6}}}\n\n'
                'event: content_block_start\ndata: {"type":"content_block_start",'
                '"index":0,"content_block":{"type":"text","text":""}}\n\n'
                'event: content_block_delta\ndata: {"type":"content_block_delta",'
                '"index":0,"delta":{"type":"text_delta","text":"All "}}\n\n'
                'event: content_block_delta\ndata: {"type":"content_block_delta",'
                '"index":0,"delta":{"type":"text_delta","text":"good."}}\n\n'
                "event: content_block_stop\ndata: "
                '{"type":"content_block_stop","index":0}\n\n'
                'event: message_delta\ndata: {"type":"message_delta",'
                '"delta":{"stop_reason":"end_turn"},"usage":{"output_tokens":4}}\n\n'
                'event: message_stop\ndata: {"type":"message_stop"}\n\n'
            )
            return httpx2.Response(
                200,
                headers={"content-type": "text/event-stream"},
                content=sse.encode("utf-8"),
            )
        return httpx2.Response(
            200,
            json={
                "id": "msg_1",
                "type": "message",
                "role": "assistant",
                "model": "claude-sonnet-4-6",
                "stop_reason": "tool_use",
                "usage": {
                    "input_tokens": 42,
                    "output_tokens": 11,
                    "cache_read_input_tokens": 10,
                    "cache_creation_input_tokens": 5,
                },
                "content": [
                    {"type": "text", "text": "Reading"},
                    {
                        "type": "tool_use",
                        "id": "tu_1",
                        "name": "read_file",
                        "input": {"path": "README.md"},
                    },
                ],
            },
        )

    async with httpx2.AsyncClient(transport=httpx2.MockTransport(_handler)) as http_cli:
        sdk = anthropic.AsyncAnthropic(
            api_key="sk-ant-test", max_retries=0, http_client=http_cli
        )
        provider = AnthropicProvider(client=sdk)
        assert provider.name == "anthropic"
        assert provider.capabilities.supports_prompt_cache is True

        resp = await provider.chat(_req())
        assert resp.stop_reason == StopReason.tool_use
        assert resp.usage.cache_read_tokens == 10
        assert resp.content[1] == ToolUseBlock(
            id="tu_1", name="read_file", input={"path": "README.md"}
        )
        assert captured[0]["body"]["system"][0]["cache_control"] == {
            "type": "ephemeral"
        }
        assert captured[0]["body"]["tools"][0]["cache_control"] == {"type": "ephemeral"}

        streamed = await collect_stream(provider.stream(_req()))
        assert streamed.content == [TextBlock(text="All good.")]
        assert streamed.usage.tokens_in == 18
        assert streamed.usage.tokens_out == 4

        assert await provider.count_tokens(_req()) == 77


@pytest.mark.unit
async def test_anthropic_provider_error_mapping_and_thinking_stream(
    test_settings: Settings,
) -> None:
    """Maps HTTP 429/401/400 errors, emits thinking+tool deltas, and reads settings."""
    from_cfg = AnthropicProvider.from_settings(test_settings)
    assert from_cfg.name == "anthropic"

    async def _raw_events() -> AsyncIterator[dict[str, Any]]:
        yield {
            "type": "content_block_delta",
            "index": 0,
            "delta": {"type": "thinking_delta", "thinking": "step 1"},
        }
        yield {
            "type": "content_block_start",
            "index": 1,
            "content_block": {"type": "tool_use", "id": "tu_2", "name": "calc"},
        }
        yield {
            "type": "content_block_delta",
            "index": 1,
            "delta": {"type": "input_json_delta", "partial_json": '{"x":1}'},
        }
        yield {"type": "content_block_stop", "index": 1}

    events = [
        e async for e in iter_anthropic_stream(_raw_events(), model="claude-sonnet-4-6")
    ]
    assert [e.type for e in events] == [
        StreamEventType.thinking_delta,
        StreamEventType.tool_call_start,
        StreamEventType.tool_call_delta,
        StreamEventType.tool_call_end,
    ]

    for status, err_cls in [
        (429, LLMRateLimitedError),
        (401, LLMAuthError),
        (400, LLMBadRequestError),
    ]:

        async def _err_handler(
            _request: httpx2.Request, code: int = status
        ) -> httpx2.Response:
            return httpx2.Response(
                code,
                headers={"retry-after": "3"} if code == 429 else {},
                json={
                    "type": "error",
                    "error": {"type": "api_error", "message": "fail"},
                },
            )

        async with httpx2.AsyncClient(
            transport=httpx2.MockTransport(_err_handler)
        ) as http_cli:
            sdk = anthropic.AsyncAnthropic(
                api_key="sk-ant-test", max_retries=0, http_client=http_cli
            )
            prov = AnthropicProvider(client=sdk)
            with pytest.raises(err_cls) as exc_info:
                await prov.chat(_req())
            if status == 429:
                assert exc_info.value.retry_after == pytest.approx(3.0)
