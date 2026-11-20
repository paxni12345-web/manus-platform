"""Unit tests for packages/llm/providers/openai_compat.py using MockTransport."""

from __future__ import annotations

import json
from typing import Any

import httpx2
import openai
import pytest

from packages.config.settings import LLMSettings
from packages.contracts.llm import (
    LLMMessage,
    LLMRequest,
    LLMRole,
    StopReason,
    TextBlock,
    ToolUseBlock,
)
from packages.contracts.tool import ToolSpec
from packages.llm.errors import (
    LLMContextTooLongError,
    LLMOverloadedError,
    LLMRateLimitedError,
)
from packages.llm.providers.openai_compat import OpenAICompatProvider
from packages.llm.streaming import collect_stream


def _req() -> LLMRequest:
    return LLMRequest(
        model="gpt-4o",
        system="Be direct.",
        messages=[LLMMessage(role=LLMRole.user, content=[TextBlock(text="Run tool")])],
        tools=[
            ToolSpec(
                name="shell_exec",
                description="Run shell",
                json_schema={
                    "type": "object",
                    "properties": {"cmd": {"type": "string"}},
                },
            )
        ],
    )


@pytest.mark.unit
async def test_openai_compat_chat_stream_custom_base_url() -> None:
    """Executes chat and SSE stream against custom base_url via MockTransport."""
    seen: list[dict[str, Any]] = []

    async def _handler(request: httpx2.Request) -> httpx2.Response:
        body = json.loads(request.content.decode("utf-8"))
        seen.append({"url": str(request.url), "body": body})
        if body.get("stream"):
            sse = (
                'data: {"id":"cmpl_s1","model":"gpt-4o","choices":[{"index":0,'
                '"delta":{"content":"Hi "},"finish_reason":null}]}\n\n'
                'data: {"id":"cmpl_s1","model":"gpt-4o","choices":[{"index":0,'
                '"delta":{"tool_calls":[{"index":0,"id":"c1","function":'
                '{"name":"shell_exec","arguments":"{\\"cmd\\":\\"ls\\"}"}}]},'
                '"finish_reason":"tool_calls"}]}\n\n'
                'data: {"id":"cmpl_s1","model":"gpt-4o","choices":[],'
                '"usage":{"prompt_tokens":11,"completion_tokens":5}}\n\n'
                "data: [DONE]\n\n"
            )
            return httpx2.Response(
                200,
                headers={"content-type": "text/event-stream"},
                content=sse.encode("utf-8"),
            )
        return httpx2.Response(
            200,
            json={
                "id": "chatcmpl_1",
                "object": "chat.completion",
                "created": 1,
                "model": "gpt-4o",
                "usage": {
                    "prompt_tokens": 25,
                    "completion_tokens": 7,
                    "prompt_tokens_details": {"cached_tokens": 12},
                },
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": "tool_calls",
                        "message": {
                            "role": "assistant",
                            "content": "Executing",
                            "tool_calls": [
                                {
                                    "id": "call_1",
                                    "type": "function",
                                    "function": {
                                        "name": "shell_exec",
                                        "arguments": '{"cmd":"pwd"}',
                                    },
                                }
                            ],
                        },
                    }
                ],
            },
        )

    base_url = "https://api.groq.com/openai/v1"
    async with httpx2.AsyncClient(transport=httpx2.MockTransport(_handler)) as http_cli:
        sdk = openai.AsyncOpenAI(
            api_key="sk-test",
            base_url=base_url,
            max_retries=0,
            http_client=http_cli,
        )
        provider = OpenAICompatProvider(client=sdk, base_url=base_url)
        assert provider.name == "openai-compat"
        assert provider.base_url == base_url

        resp = await provider.chat(_req())
        assert seen[0]["url"].startswith(base_url)
        assert resp.stop_reason == StopReason.tool_use
        assert resp.usage.cache_read_tokens == 12
        assert resp.content[1] == ToolUseBlock(
            id="call_1", name="shell_exec", input={"cmd": "pwd"}
        )

        streamed = await collect_stream(provider.stream(_req()))
        assert streamed.stop_reason == StopReason.tool_use
        assert streamed.usage.tokens_in == 11
        assert streamed.content == [
            TextBlock(text="Hi "),
            ToolUseBlock(id="c1", name="shell_exec", input={"cmd": "ls"}),
        ]
        assert await provider.count_tokens(_req()) > 0


@pytest.mark.unit
async def test_openai_compat_error_mapping_and_from_settings() -> None:
    """Maps 429/400-context/500 errors and loads base_url from LLMSettings."""
    cfg = LLMSettings(
        _env_file=None,  # type: ignore[call-arg]
        openai_base_url="https://api.fireworks.ai/inference/v1/",  # type: ignore[arg-type]
    )
    from_cfg = OpenAICompatProvider.from_settings(cfg)
    assert from_cfg.base_url == "https://api.fireworks.ai/inference/v1"

    cases = [
        (429, "rate limit", LLMRateLimitedError),
        (400, "maximum context length exceeded", LLMContextTooLongError),
        (500, "server fault", LLMOverloadedError),
    ]
    for status, msg, err_cls in cases:

        async def _err_handler(
            _request: httpx2.Request, code: int = status, text: str = msg
        ) -> httpx2.Response:
            return httpx2.Response(
                code,
                headers={"Retry-After": "2"} if code == 429 else {},
                json={"error": {"message": text, "type": "api_error"}},
            )

        async with httpx2.AsyncClient(
            transport=httpx2.MockTransport(_err_handler)
        ) as http_cli:
            sdk = openai.AsyncOpenAI(
                api_key="sk-test", max_retries=0, http_client=http_cli
            )
            prov = OpenAICompatProvider(client=sdk)
            with pytest.raises(err_cls):
                await prov.chat(_req())
