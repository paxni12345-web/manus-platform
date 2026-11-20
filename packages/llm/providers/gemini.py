"""Google Gemini LLMProvider using google-genai async SDK lazily.

Callers: ProviderRegistry, LLM router/fallback chains, and unit tests.
Constraints: Supports function calling, multimodal image inputs, and async streaming.
"""

from __future__ import annotations

import importlib
import json
from collections.abc import AsyncIterator, Mapping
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
from packages.llm.message_builder import build_gemini_messages
from packages.llm.response_parser import (
    extract_usage,
    map_stop_reason,
    parse_gemini_response,
    read_field,
    read_int_field,
)
from packages.llm.streaming import tool_stream_event
from packages.llm.tool_schema_converter import to_gemini_tools

if TYPE_CHECKING:
    from packages.config import LLMSettings, Settings

_ET = StreamEventType


async def iter_gemini_stream(
    chunks: AsyncIterator[Any], *, model: str
) -> AsyncIterator[StreamEvent]:
    """Translate Google GenAI async response chunks into normalized StreamEvents."""
    raw_id: str | None = None
    has_tools, tool_idx, last_reason = False, 0, None
    async for chunk in chunks:
        raw_id = read_field(chunk, "response_id") or raw_id
        cm = str(read_field(chunk, "model_version") or model)
        if candidates := read_field(chunk, "candidates", []) or []:
            parts = read_field(read_field(candidates[0], "content"), "parts", []) or []
            for part in parts:
                if read_field(part, "thought", False):
                    continue
                if isinstance((text := read_field(part, "text")), str) and text:
                    yield StreamEvent(type=_ET.text_delta, text=text, model=cm)
                if (fc := read_field(part, "function_call")) is not None:
                    has_tools, args = True, read_field(fc, "args", {})
                    args_s = (
                        json.dumps(dict(args), ensure_ascii=False)
                        if isinstance(args, Mapping)
                        else str(args or "{}")
                    )
                    cid = str(read_field(fc, "id") or f"gemini_call_{tool_idx}")
                    nm = str(read_field(fc, "name", ""))
                    yield tool_stream_event(
                        _ET.tool_call_start,
                        cm,
                        tool_idx,
                        call_id=cid,
                        name=nm,
                        arguments_delta=args_s,
                    )
                    tool_idx += 1
            if (fin := read_field(candidates[0], "finish_reason")) is not None:
                last_reason = map_stop_reason("gemini", fin, has_tools=has_tools)
        if (um := read_field(chunk, "usage_metadata")) is not None:
            u = extract_usage("gemini", um)
            yield StreamEvent(type=_ET.usage, usage=u, model=cm, raw_id=raw_id)
    stop = last_reason or (StopReason.tool_use if has_tools else StopReason.end_turn)
    yield StreamEvent(
        type=_ET.message_stop, stop_reason=stop, model=model, raw_id=raw_id
    )


class GeminiProvider:
    """LLMProvider implementation backed by Google GenAI async client."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        client: Any | None = None,
        default_model: str = "gemini-2.5-pro",
    ) -> None:
        self._api_key = api_key
        self._client = client
        self._default_model = default_model

    @classmethod
    def from_settings(
        cls, settings: LLMSettings | Settings | None = None
    ) -> GeminiProvider:
        """Construct a GeminiProvider from LLMSettings or root Settings."""
        if settings is None:
            from packages.config import get_settings

            llm_cfg: Any = get_settings().llm
        else:
            llm_cfg = getattr(settings, "llm", settings)
        return cls(
            api_key=unwrap_secret(getattr(llm_cfg, "gemini_api_key", None)),
        )

    @property
    def name(self) -> str:
        """Canonical provider identifier."""
        return "gemini"

    @property
    def capabilities(self) -> ProviderCapabilities:
        """Declared Gemini capabilities."""
        return ProviderCapabilities(max_context_tokens=1_048_576)

    def _get_client(self) -> Any:
        if self._client is None:
            try:
                genai = importlib.import_module("google.genai")
            except ModuleNotFoundError as exc:
                raise LLMError(
                    "google-genai SDK is not installed in the current environment",
                    code=ErrorCode.INTERNAL_ERROR,
                    provider=self.name,
                    retryable=False,
                ) from exc
            kwargs: dict[str, Any] = {}
            if self._api_key:
                kwargs["api_key"] = self._api_key
            self._client = genai.Client(**kwargs)
        return self._client

    def _build_call_kwargs(self, request: LLMRequest) -> dict[str, Any]:
        system_instruction, contents = build_gemini_messages(request)
        tools = to_gemini_tools(request.tools)
        config: dict[str, Any] = {
            "max_output_tokens": request.max_tokens,
            "temperature": request.temperature,
        }
        if system_instruction:
            config["system_instruction"] = system_instruction
        if tools:
            config["tools"] = tools
        return {
            "model": request.model or self._default_model,
            "contents": contents,
            "config": config,
        }

    async def chat(self, request: LLMRequest) -> LLMResponse:
        """Invoke Gemini generate_content and return canonical LLMResponse."""
        kwargs = self._build_call_kwargs(request)
        client = self._get_client()
        try:
            raw = await client.aio.models.generate_content(**kwargs)
        except LLMError:
            raise
        except Exception as exc:
            raise map_provider_error(
                exc, provider=self.name, model=str(kwargs["model"])
            ) from exc
        return parse_gemini_response(raw, model=str(kwargs["model"]))

    async def stream(self, request: LLMRequest) -> AsyncIterator[StreamEvent]:
        """Stream Gemini chunks and yield normalized StreamEvents."""
        kwargs = self._build_call_kwargs(request)
        model = str(kwargs["model"])
        client = self._get_client()
        try:
            raw_stream = await client.aio.models.generate_content_stream(**kwargs)
            async for event in iter_gemini_stream(raw_stream, model=model):
                yield event
        except LLMError:
            raise
        except Exception as exc:
            raise map_provider_error(exc, provider=self.name, model=model) from exc

    async def count_tokens(self, request: LLMRequest) -> int:
        """Count prompt tokens via Gemini count_tokens or deterministic estimate."""
        client = self._get_client()
        models_api = getattr(getattr(client, "aio", None), "models", None)
        counter = getattr(models_api, "count_tokens", None)
        if not callable(counter):
            return estimate_request_tokens(request)
        _sys, contents = build_gemini_messages(request)
        try:
            result = await counter(
                model=request.model or self._default_model,
                contents=contents,
            )
            return read_int_field(result, "total_tokens")
        except Exception:
            return estimate_request_tokens(request)


__all__ = ["GeminiProvider", "iter_gemini_stream"]
