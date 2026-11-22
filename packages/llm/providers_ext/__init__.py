"""Extended LLM provider adapters and shared OpenAI-compatible HTTP transport.

Callers: ProviderRegistry, router, and unit tests.
Constraints: Imports only contracts, llm.*, httpx, and stdlib; never logs API keys.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any

import httpx

from packages.contracts.llm import LLMRequest, LLMResponse, StopReason
from packages.llm.base import (
    ProviderCapabilities,
    StreamEvent,
    StreamEventType,
    estimate_request_tokens,
    unwrap_secret,
)
from packages.llm.errors import LLMError, map_http_status_error, map_provider_error
from packages.llm.message_builder import build_openai_messages
from packages.llm.response_parser import (
    extract_usage,
    map_stop_reason,
    parse_openai_response,
    read_field,
    read_int_field,
)
from packages.llm.streaming import tool_stream_event
from packages.llm.tool_schema_converter import to_openai_tools

_ET = StreamEventType


@dataclass(frozen=True, slots=True)
class ProviderEndpointConfig:
    """HTTP endpoint configuration for an OpenAI-compatible provider."""

    provider_name: str
    base_url: str
    default_model: str
    timeout_seconds: float = 60.0
    max_context_tokens: int = 128_000
    supports_tools: bool = True
    supports_vision: bool = False
    supports_prompt_cache: bool = False


def build_chat_payload(
    request: LLMRequest,
    *,
    default_model: str,
    stream: bool = False,
) -> dict[str, Any]:
    """Build an OpenAI-compatible /chat/completions JSON payload."""
    payload: dict[str, Any] = {
        "model": request.model or default_model,
        "messages": build_openai_messages(request),
        "max_tokens": request.max_tokens,
        "temperature": request.temperature,
    }
    tools = to_openai_tools(request.tools)
    if tools:
        payload["tools"] = tools
    if stream:
        payload["stream"] = True
        payload["stream_options"] = {"include_usage": True}
    return payload


def _extract_error_message(response: httpx.Response) -> tuple[str, str | None]:
    try:
        data = response.json()
    except ValueError:
        return response.text or f"HTTP {response.status_code}", None
    if isinstance(data, dict):
        err = data.get("error")
        if isinstance(err, dict):
            msg = str(
                err.get("message") or response.text or f"HTTP {response.status_code}"
            )
            code = err.get("code") or err.get("type")
            return msg, str(code) if code is not None else None
        if "message" in data:
            return str(data["message"]), None
    return response.text or f"HTTP {response.status_code}", None


async def iter_sse_chunks(
    response: httpx.Response, *, model: str
) -> AsyncIterator[StreamEvent]:
    """Parse OpenAI-compatible SSE lines into normalized StreamEvents."""
    raw_id: str | None = None
    has_tools = False
    last_reason: StopReason | None = None

    async for line in response.aiter_lines():
        stripped = line.strip()
        if not stripped or not stripped.startswith("data:"):
            continue
        data_str = stripped[5:].strip()
        if data_str == "[DONE]":
            break
        try:
            chunk: dict[str, Any] = json.loads(data_str)
        except ValueError:
            continue
        raw_id = read_field(chunk, "id") or raw_id
        cm = str(read_field(chunk, "model") or model)
        if (ur := read_field(chunk, "usage")) is not None:
            usage = extract_usage("openai", ur)
            yield StreamEvent(type=_ET.usage, usage=usage, model=cm, raw_id=raw_id)
        choices = read_field(chunk, "choices", []) or []
        if not choices:
            continue
        delta = read_field(choices[0], "delta")
        if isinstance((text := read_field(delta, "content")), str) and text:
            yield StreamEvent(type=_ET.text_delta, text=text, model=cm, raw_id=raw_id)
        for tc in read_field(delta, "tool_calls", []) or []:
            has_tools = True
            fn = read_field(tc, "function")
            args = str(read_field(fn, "arguments", "") or "")
            yield tool_stream_event(
                _ET.tool_call_delta,
                cm,
                read_int_field(tc, "index"),
                call_id=read_field(tc, "id"),
                name=read_field(fn, "name"),
                arguments_delta=args,
                raw_id=raw_id,
            )
        if (fin := read_field(choices[0], "finish_reason")) is not None:
            last_reason = map_stop_reason("openai", fin, has_tools=has_tools)

    stop = last_reason or (StopReason.tool_use if has_tools else StopReason.end_turn)
    yield StreamEvent(
        type=_ET.message_stop, stop_reason=stop, model=model, raw_id=raw_id
    )


class OpenAICompatHTTPAdapter:
    """Shared async httpx adapter for OpenAI-compatible extended providers."""

    def __init__(
        self,
        config: ProviderEndpointConfig,
        *,
        api_key: Any = None,
        extra_headers: dict[str, str] | None = None,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self._config = config
        self._api_key = unwrap_secret(api_key)
        self._extra_headers = dict(extra_headers or {})
        self._http_client = http_client

    @property
    def name(self) -> str:
        """Canonical provider identifier."""
        return self._config.provider_name

    @property
    def base_url(self) -> str:
        """Configured provider base URL."""
        return self._config.base_url.rstrip("/")

    @property
    def capabilities(self) -> ProviderCapabilities:
        """Static capability flags for this provider."""
        return ProviderCapabilities(
            supports_tools=self._config.supports_tools,
            supports_vision=self._config.supports_vision,
            supports_streaming=True,
            supports_prompt_cache=self._config.supports_prompt_cache,
            max_context_tokens=self._config.max_context_tokens,
        )

    def _build_headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json", **self._extra_headers}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        return headers

    async def _post_json(
        self,
        url: str,
        payload: dict[str, Any],
        *,
        headers: dict[str, str],
        model: str,
        provider_name: str | None = None,
    ) -> dict[str, Any]:
        pname = provider_name or self.name
        try:
            if self._http_client is not None:
                resp = await self._http_client.post(url, json=payload, headers=headers)
            else:
                async with httpx.AsyncClient(
                    timeout=self._config.timeout_seconds
                ) as client:
                    resp = await client.post(url, json=payload, headers=headers)
        except LLMError:
            raise
        except Exception as exc:
            raise map_provider_error(exc, provider=pname, model=model) from exc

        if resp.status_code >= 400:
            msg, code = _extract_error_message(resp)
            raise map_http_status_error(
                resp.status_code,
                msg,
                provider=pname,
                model=model,
                headers=resp.headers,
                error_code=code,
            )
        data: dict[str, Any] = resp.json()
        return data

    async def chat(self, request: LLMRequest) -> LLMResponse:
        """Execute a non-streaming completion request."""
        payload = build_chat_payload(
            request, default_model=self._config.default_model, stream=False
        )
        model = str(payload["model"])
        url = f"{self.base_url}/chat/completions"
        data = await self._post_json(
            url, payload, headers=self._build_headers(), model=model
        )
        return parse_openai_response(data, model=model)

    async def stream(self, request: LLMRequest) -> AsyncIterator[StreamEvent]:
        """Execute a streaming completion request yielding normalized StreamEvents."""
        payload = build_chat_payload(
            request, default_model=self._config.default_model, stream=True
        )
        model = str(payload["model"])
        url = f"{self.base_url}/chat/completions"
        headers = self._build_headers()

        try:
            if self._http_client is not None:
                async with self._http_client.stream(
                    "POST", url, json=payload, headers=headers
                ) as resp:
                    if resp.status_code >= 400:
                        await resp.aread()
                        msg, code = _extract_error_message(resp)
                        raise map_http_status_error(
                            resp.status_code,
                            msg,
                            provider=self.name,
                            model=model,
                            headers=resp.headers,
                            error_code=code,
                        )
                    async for event in iter_sse_chunks(resp, model=model):
                        yield event
                return

            async with (
                httpx.AsyncClient(timeout=self._config.timeout_seconds) as client,
                client.stream("POST", url, json=payload, headers=headers) as resp,
            ):
                if resp.status_code >= 400:
                    await resp.aread()
                    msg, code = _extract_error_message(resp)
                    raise map_http_status_error(
                        resp.status_code,
                        msg,
                        provider=self.name,
                        model=model,
                        headers=resp.headers,
                        error_code=code,
                    )
                async for event in iter_sse_chunks(resp, model=model):
                    yield event
        except LLMError:
            raise
        except Exception as exc:
            raise map_provider_error(exc, provider=self.name, model=model) from exc

    async def count_tokens(self, request: LLMRequest) -> int:
        """Estimate request tokens deterministically."""
        return estimate_request_tokens(request)


__all__ = [
    "OpenAICompatHTTPAdapter",
    "ProviderEndpointConfig",
    "build_chat_payload",
    "iter_sse_chunks",
]
