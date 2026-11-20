"""OpenAI-compatible LLMProvider supporting configurable base_url endpoints.

Callers: ProviderRegistry, LLM router/fallback chains, and unit tests.
Constraints: Supports OpenAI, Groq, Fireworks, and custom gateways via base_url.
"""

from __future__ import annotations

import importlib
from collections.abc import AsyncIterator
from typing import TYPE_CHECKING, Any

from packages.contracts.errors import ErrorCode
from packages.contracts.llm import LLMRequest, LLMResponse, StopReason
from packages.llm.base import (
    ProviderCapabilities,
    StreamEvent,
    StreamEventType,
    estimate_request_tokens,
    unwrap_secret,
)
from packages.llm.errors import LLMError, map_provider_error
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

if TYPE_CHECKING:
    from packages.config import LLMSettings, Settings

_ET = StreamEventType


async def iter_openai_stream(
    chunks: AsyncIterator[Any], *, model: str
) -> AsyncIterator[StreamEvent]:
    """Translate OpenAI ChatCompletionChunk stream into normalized StreamEvents."""
    raw_id: str | None = None
    has_tools, last_reason = False, None
    async for chunk in chunks:
        raw_id = read_field(chunk, "id") or raw_id
        cm = str(read_field(chunk, "model") or model)
        if (ur := read_field(chunk, "usage")) is not None:
            u = extract_usage("openai", ur)
            yield StreamEvent(type=_ET.usage, usage=u, model=cm, raw_id=raw_id)
        if not (choices := read_field(chunk, "choices", []) or []):
            continue
        delta = read_field(choices[0], "delta")
        if isinstance((text := read_field(delta, "content")), str) and text:
            yield StreamEvent(type=_ET.text_delta, text=text, model=cm, raw_id=raw_id)
        for tc in read_field(delta, "tool_calls", []) or []:
            has_tools, fn = True, read_field(tc, "function")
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


class OpenAICompatProvider:
    """LLMProvider backed by AsyncOpenAI for OpenAI, Groq, Fireworks, or vLLM."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        base_url: str | None = None,
        client: Any | None = None,
        default_model: str = "gpt-4o",
        provider_name: str = "openai-compat",
        include_usage_in_stream: bool = True,
        timeout_seconds: float = 120.0,
    ) -> None:
        self._api_key = api_key
        self._base_url = base_url.rstrip("/") if base_url else None
        self._client = client
        self._default_model = default_model
        self._provider_name = provider_name
        self._include_usage_in_stream = include_usage_in_stream
        self._timeout_seconds = timeout_seconds

    @classmethod
    def from_settings(
        cls, settings: LLMSettings | Settings | None = None
    ) -> OpenAICompatProvider:
        """Construct an OpenAICompatProvider from LLMSettings or root Settings."""
        if settings is None:
            from packages.config import get_settings

            llm_cfg: Any = get_settings().llm
        else:
            llm_cfg = getattr(settings, "llm", settings)
        raw_base = getattr(llm_cfg, "openai_base_url", None)
        return cls(
            api_key=unwrap_secret(getattr(llm_cfg, "openai_api_key", None)),
            base_url=str(raw_base) if raw_base is not None else None,
        )

    @property
    def name(self) -> str:
        """Canonical provider identifier."""
        return self._provider_name

    @property
    def base_url(self) -> str | None:
        """Configured OpenAI-compatible API base URL, or None for default OpenAI."""
        return self._base_url

    @property
    def capabilities(self) -> ProviderCapabilities:
        """Declared OpenAI-compatible capabilities."""
        return ProviderCapabilities(max_context_tokens=128_000)

    def _get_client(self) -> Any:
        if self._client is None:
            try:
                sdk = importlib.import_module("openai")
            except ModuleNotFoundError as exc:
                raise LLMError(
                    "openai SDK is not installed in the current environment",
                    code=ErrorCode.INTERNAL_ERROR,
                    provider=self.name,
                    retryable=False,
                ) from exc
            kwargs: dict[str, Any] = {
                "max_retries": 0,
                "timeout": self._timeout_seconds,
            }
            if self._api_key:
                kwargs["api_key"] = self._api_key
            if self._base_url:
                kwargs["base_url"] = self._base_url
            self._client = sdk.AsyncOpenAI(**kwargs)
        return self._client

    def _build_params(self, request: LLMRequest) -> dict[str, Any]:
        params: dict[str, Any] = {
            "model": request.model or self._default_model,
            "messages": build_openai_messages(request),
            "max_tokens": request.max_tokens,
            "temperature": request.temperature,
        }
        tools = to_openai_tools(request.tools)
        if tools:
            params["tools"] = tools
        return params

    async def chat(self, request: LLMRequest) -> LLMResponse:
        """Invoke Chat Completions API and return canonical LLMResponse."""
        params = self._build_params(request)
        client = self._get_client()
        try:
            raw = await client.chat.completions.create(**params)
        except LLMError:
            raise
        except Exception as exc:
            raise map_provider_error(
                exc, provider=self.name, model=str(params["model"])
            ) from exc
        return parse_openai_response(raw, model=str(params["model"]))

    async def stream(self, request: LLMRequest) -> AsyncIterator[StreamEvent]:
        """Stream Chat Completions chunks and yield normalized StreamEvents."""
        params = self._build_params(request)
        model = str(params["model"])
        client = self._get_client()
        stream_kwargs: dict[str, Any] = {**params, "stream": True}
        if self._include_usage_in_stream:
            stream_kwargs["stream_options"] = {"include_usage": True}
        try:
            raw_stream = await client.chat.completions.create(**stream_kwargs)
            async for event in iter_openai_stream(raw_stream, model=model):
                yield event
        except LLMError:
            raise
        except Exception as exc:
            raise map_provider_error(exc, provider=self.name, model=model) from exc

    async def count_tokens(self, request: LLMRequest) -> int:
        """Estimate request tokens deterministically for OpenAI-compatible endpoints."""
        return estimate_request_tokens(request)


__all__ = ["OpenAICompatProvider", "iter_openai_stream"]
