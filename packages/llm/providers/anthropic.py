"""Anthropic Messages LLMProvider using the official async SDK lazily.

Callers: ProviderRegistry, LLM router/fallback chains, and unit tests.
Constraints: Attaches prompt cache breakpoints, supports tools/images/thinking/stream.
"""

from __future__ import annotations

import importlib
import inspect
from collections.abc import AsyncIterator
from typing import TYPE_CHECKING, Any

from packages.contracts.errors import ErrorCode
from packages.contracts.llm import LLMRequest, LLMResponse
from packages.llm.base import (
    ProviderCapabilities,
    StreamEvent,
    StreamEventType,
    estimate_request_tokens,
    unwrap_secret,
)
from packages.llm.errors import LLMError, map_provider_error
from packages.llm.message_builder import build_anthropic_messages
from packages.llm.response_parser import (
    extract_usage,
    map_stop_reason,
    parse_anthropic_response,
    read_field,
    read_int_field,
)
from packages.llm.streaming import tool_stream_event
from packages.llm.tool_schema_converter import to_anthropic_tools

if TYPE_CHECKING:
    from packages.config import LLMSettings, Settings

_ET = StreamEventType


async def iter_anthropic_stream(
    events: AsyncIterator[Any], *, model: str
) -> AsyncIterator[StreamEvent]:
    """Translate raw Anthropic SDK stream events into normalized StreamEvents."""
    raw_id: str | None = None
    has_tools, open_tools, usage = False, set[int](), None
    async for ev in events:
        etype, idx = read_field(ev, "type"), read_int_field(ev, "index")
        if etype == "message_start":
            msg = read_field(ev, "message")
            raw_id = read_field(msg, "id")
            usage = extract_usage("anthropic", read_field(msg, "usage"))
        elif etype == "content_block_start":
            blk = read_field(ev, "content_block")
            if read_field(blk, "type") == "tool_use":
                has_tools = True
                open_tools.add(idx)
                cid = str(read_field(blk, "id", f"tool_{idx}"))
                nm = str(read_field(blk, "name", ""))
                yield tool_stream_event(
                    _ET.tool_call_start, model, idx, call_id=cid, name=nm, raw_id=raw_id
                )
        elif etype == "content_block_delta":
            delta = read_field(ev, "delta")
            dtype = read_field(delta, "type")
            if dtype in ("text_delta", "thinking_delta"):
                et = _ET.text_delta if dtype == "text_delta" else _ET.thinking_delta
                val = str(read_field(delta, dtype.removesuffix("_delta"), ""))
                yield StreamEvent(type=et, index=idx, text=val, model=model)
            elif dtype == "input_json_delta":
                pjson = str(read_field(delta, "partial_json", ""))
                yield tool_stream_event(
                    _ET.tool_call_delta, model, idx, arguments_delta=pjson
                )
        elif etype == "content_block_stop" and idx in open_tools:
            open_tools.remove(idx)
            yield tool_stream_event(_ET.tool_call_end, model, idx)
        elif etype == "message_delta":
            if (du := read_field(ev, "usage")) is not None:
                base = usage or extract_usage("anthropic", None)
                usage = base.model_copy(
                    update={"tokens_out": read_int_field(du, "output_tokens")}
                )
            rsn = read_field(read_field(ev, "delta"), "stop_reason")
            stop = map_stop_reason("anthropic", rsn, has_tools=has_tools)
            yield StreamEvent(
                type=_ET.usage,
                usage=usage,
                stop_reason=stop,
                model=model,
                raw_id=raw_id,
            )
        elif etype == "message_stop":
            yield StreamEvent(type=_ET.message_stop, model=model, raw_id=raw_id)


class AnthropicProvider:
    """LLMProvider implementation backed by Anthropic's official AsyncAnthropic SDK."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        client: Any | None = None,
        default_model: str = "claude-sonnet-4-6",
        enable_thinking: bool = False,
        thinking_budget_tokens: int = 2048,
        cache_system: bool = True,
        cache_tools: bool = True,
        timeout_seconds: float = 120.0,
    ) -> None:
        self._api_key = api_key
        self._client = client
        self._default_model = default_model
        self._enable_thinking = enable_thinking
        self._thinking_budget_tokens = thinking_budget_tokens
        self._cache_system = cache_system
        self._cache_tools = cache_tools
        self._timeout_seconds = timeout_seconds

    @classmethod
    def from_settings(
        cls, settings: LLMSettings | Settings | None = None
    ) -> AnthropicProvider:
        """Construct an AnthropicProvider from LLMSettings or root Settings."""
        if settings is None:
            from packages.config import get_settings

            llm_cfg: Any = get_settings().llm
        else:
            llm_cfg = getattr(settings, "llm", settings)
        key = unwrap_secret(getattr(llm_cfg, "anthropic_api_key", None))
        model = getattr(llm_cfg, "default_executor_model", "claude-sonnet-4-6")
        return cls(api_key=key, default_model=str(model))

    @property
    def name(self) -> str:
        """Canonical provider identifier."""
        return "anthropic"

    @property
    def capabilities(self) -> ProviderCapabilities:
        """Declared Anthropic Messages capabilities."""
        return ProviderCapabilities(
            supports_prompt_cache=True, supports_thinking=self._enable_thinking
        )

    def _get_client(self) -> Any:
        if self._client is None:
            try:
                sdk = importlib.import_module("anthropic")
            except ModuleNotFoundError as exc:
                raise LLMError(
                    "anthropic SDK is not installed in the current environment",
                    code=ErrorCode.INTERNAL_ERROR,
                    provider=self.name,
                    retryable=False,
                ) from exc
            kw: dict[str, Any] = {"max_retries": 0, "timeout": self._timeout_seconds}
            if self._api_key:
                kw["api_key"] = self._api_key
            self._client = sdk.AsyncAnthropic(**kw)
        return self._client

    def _base_payload(
        self, request: LLMRequest, *, cache_system: bool, cache_tools: bool
    ) -> dict[str, Any]:
        payload = build_anthropic_messages(request, cache_system=cache_system)
        tools = to_anthropic_tools(request.tools, cache_last=cache_tools)
        params: dict[str, Any] = {
            "model": request.model or self._default_model,
            "messages": payload.messages,
        }
        if payload.system:
            params["system"] = payload.system
        if tools:
            params["tools"] = tools
        return params

    def _accepts_temperature_kwarg(self) -> bool:
        try:
            ps = inspect.signature(self._get_client().messages.create).parameters
        except (TypeError, ValueError, AttributeError, LLMError):
            return False
        kw = inspect.Parameter.VAR_KEYWORD
        return "temperature" in ps or any(p.kind is kw for p in ps.values())

    def _build_params(self, request: LLMRequest) -> dict[str, Any]:
        params = self._base_payload(
            request, cache_system=self._cache_system, cache_tools=self._cache_tools
        )
        params["max_tokens"] = request.max_tokens
        temp = 1.0 if self._enable_thinking else request.temperature
        if self._enable_thinking:
            budget = self._thinking_budget_tokens
            params["thinking"] = {"type": "enabled", "budget_tokens": budget}
        key = "temperature" if self._accepts_temperature_kwarg() else "extra_body"
        params[key] = temp if key == "temperature" else {"temperature": temp}
        return params

    async def chat(self, request: LLMRequest) -> LLMResponse:
        """Invoke Anthropic Messages completion and return canonical LLMResponse."""
        params = self._build_params(request)
        client = self._get_client()
        try:
            raw = await client.messages.create(**params)
        except LLMError:
            raise
        except Exception as exc:
            raise map_provider_error(
                exc, provider=self.name, model=str(params["model"])
            ) from exc
        return parse_anthropic_response(raw, model=str(params["model"]))

    async def stream(self, request: LLMRequest) -> AsyncIterator[StreamEvent]:
        """Stream Anthropic Messages events and yield normalized StreamEvents."""
        params = self._build_params(request)
        model, api = str(params["model"]), self._get_client().messages
        try:
            stream_ctx = getattr(api, "stream", None)
            if callable(stream_ctx):
                async with stream_ctx(**params) as raw_stream:
                    async for event in iter_anthropic_stream(raw_stream, model=model):
                        yield event
                return
            raw_stream = await api.create(**params, stream=True)
            async for event in iter_anthropic_stream(raw_stream, model=model):
                yield event
        except LLMError:
            raise
        except Exception as exc:
            raise map_provider_error(exc, provider=self.name, model=model) from exc

    async def count_tokens(self, request: LLMRequest) -> int:
        """Count prompt tokens via Anthropic count_tokens or heuristic fallback."""
        counter = getattr(self._get_client().messages, "count_tokens", None)
        if not callable(counter):
            return estimate_request_tokens(request)
        kw = self._base_payload(request, cache_system=False, cache_tools=False)
        try:
            result = await counter(**kw)
            return read_int_field(result, "input_tokens")
        except Exception:
            return estimate_request_tokens(request)


__all__ = ["AnthropicProvider", "iter_anthropic_stream"]
