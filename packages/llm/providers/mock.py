"""Deterministic scripted LLMProvider for unit/integration tests and mock evals.

Callers: ProviderRegistry, evals runner (--mode mock), and test suites.
Constraints: Supports ordered response sequences, matcher rules, YAML scripts, stream.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator, Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from packages.contracts.errors import ErrorCode
from packages.contracts.llm import (
    LLMRequest,
    LLMResponse,
    StopReason,
    TextBlock,
    ToolUseBlock,
    Usage,
)
from packages.llm.base import (
    ProviderCapabilities,
    StreamEvent,
    StreamEventType,
    estimate_request_tokens,
    estimate_text_tokens,
)
from packages.llm.errors import LLMError

ScriptItem = LLMResponse | Mapping[str, Any] | str | BaseException


class MockScriptExhaustedError(LLMError):
    """Raised when MockProvider receives a request after exhausting scripted steps."""

    def __init__(self, call_count: int, *, source: str | None = None) -> None:
        origin = f" ({source})" if source else ""
        super().__init__(
            f"MockProvider script exhausted after {call_count} call(s){origin}",
            code=ErrorCode.INTERNAL_ERROR,
            provider="mock",
            details={"call_count": call_count, "source": source or ""},
            retryable=False,
        )


@dataclass
class MockMatcher:
    """Conditional response rule evaluated in order before sequential responses."""

    predicate: Callable[[LLMRequest], bool]
    response: ScriptItem | Callable[[LLMRequest], ScriptItem]
    max_uses: int | None = None
    uses: int = 0

    def matches(self, request: LLMRequest) -> bool:
        """Return True if matcher quota remains and predicate accepts request."""
        if self.max_uses is not None and self.uses >= self.max_uses:
            return False
        return bool(self.predicate(request))

    def resolve(self, request: LLMRequest) -> LLMResponse:
        """Produce LLMResponse or raise scripted exception for matching request."""
        self.uses += 1
        outcome = self.response(request) if callable(self.response) else self.response
        if isinstance(outcome, BaseException):
            raise outcome
        return _coerce_response(outcome, default_model=request.model)


def _coerce_response(item: ScriptItem, *, default_model: str) -> LLMResponse:
    """Convert raw text, mapping, or LLMResponse into validated LLMResponse."""
    if isinstance(item, BaseException):
        raise item
    if isinstance(item, LLMResponse):
        return item
    if isinstance(item, str):
        return LLMResponse(
            content=[TextBlock(text=item)],
            stop_reason=StopReason.end_turn,
            usage=Usage(tokens_in=10, tokens_out=max(1, estimate_text_tokens(item))),
            model=default_model,
        )
    allowed = ("content", "stop_reason", "usage", "model", "raw_id")
    payload: dict[str, Any] = {k: item[k] for k in allowed if k in item}
    payload.setdefault("model", default_model)
    payload.setdefault("usage", {})
    payload.setdefault("stop_reason", StopReason.end_turn)
    return LLMResponse.model_validate(payload)


def _chunk_string(text: str, size: int) -> list[str]:
    step = max(1, size)
    return [text[i : i + step] for i in range(0, len(text), step)] if text else []


async def iter_response_stream(
    response: LLMResponse, *, chunk_size: int = 24
) -> AsyncIterator[StreamEvent]:
    """Emit deterministic StreamEvents for any pre-materialized LLMResponse."""

    def _ev(etype: StreamEventType, **kw: Any) -> StreamEvent:
        return StreamEvent(
            type=etype, model=response.model, raw_id=response.raw_id, **kw
        )

    tool_idx = 0
    for block in response.content:
        if isinstance(block, TextBlock):
            for piece in _chunk_string(block.text, chunk_size):
                yield _ev(StreamEventType.text_delta, text=piece)
        elif isinstance(block, ToolUseBlock):
            yield _ev(
                StreamEventType.tool_call_start,
                index=tool_idx,
                tool_call_id=block.id,
                tool_name=block.name,
            )
            args_json = json.dumps(block.input, ensure_ascii=False)
            for piece in _chunk_string(args_json, chunk_size):
                yield _ev(
                    StreamEventType.tool_call_delta,
                    index=tool_idx,
                    arguments_delta=piece,
                )
            yield _ev(StreamEventType.tool_call_end, index=tool_idx)
            tool_idx += 1
    yield _ev(
        StreamEventType.usage,
        usage=response.usage,
        stop_reason=response.stop_reason,
    )
    yield _ev(StreamEventType.message_stop, stop_reason=response.stop_reason)


class MockProvider:
    """Deterministic scripted LLMProvider for tests without network calls."""

    def __init__(
        self,
        responses: Sequence[ScriptItem] = (),
        *,
        matchers: Sequence[MockMatcher] = (),
        default_model: str = "claude-sonnet-4-6",
        chunk_size: int = 24,
        source: str | None = None,
    ) -> None:
        self._responses = list(responses)
        self._matchers = list(matchers)
        self._default_model = default_model
        self._chunk_size = max(1, chunk_size)
        self._source = source
        self._cursor = 0
        self._calls: list[LLMRequest] = []

    @classmethod
    def from_yaml(cls, path: Path | str, *, chunk_size: int = 24) -> MockProvider:
        """Load a deterministic response script from a YAML fixture file."""
        file_path = Path(path)
        raw = yaml.safe_load(file_path.read_text(encoding="utf-8"))
        if not isinstance(raw, Mapping):
            raise ValueError(f"Invalid mock script YAML in {file_path}")
        default_model = str(raw.get("model") or "claude-sonnet-4-6")
        items = raw.get("responses", [])
        if not isinstance(items, Sequence) or isinstance(items, str):
            raise ValueError(f"'responses' must be a list in {file_path}")
        parsed = [_coerce_response(x, default_model=default_model) for x in items]
        return cls(
            parsed, default_model=default_model, chunk_size=chunk_size, source=str(path)
        )

    @property
    def name(self) -> str:
        """Canonical provider identifier."""
        return "mock"

    @property
    def capabilities(self) -> ProviderCapabilities:
        """Capabilities reported by MockProvider."""
        return ProviderCapabilities(
            supports_tools=True,
            supports_vision=True,
            supports_streaming=True,
            supports_prompt_cache=True,
            supports_thinking=True,
            max_context_tokens=200_000,
        )

    @property
    def calls(self) -> list[LLMRequest]:
        """Ordered list of all LLMRequest objects received so far."""
        return list(self._calls)

    @property
    def remaining(self) -> int:
        """Number of unconsumed sequential responses left."""
        return max(0, len(self._responses) - self._cursor)

    def reset(self) -> None:
        """Rewind cursor, matcher counters, and recorded calls."""
        self._cursor = 0
        self._calls.clear()
        for matcher in self._matchers:
            matcher.uses = 0

    async def chat(self, request: LLMRequest) -> LLMResponse:
        """Return next matching/queued scripted response or raise if exhausted."""
        self._calls.append(request)
        for matcher in self._matchers:
            if matcher.matches(request):
                return matcher.resolve(request)
        if self._cursor >= len(self._responses):
            raise MockScriptExhaustedError(len(self._calls) - 1, source=self._source)
        item = self._responses[self._cursor]
        self._cursor += 1
        return _coerce_response(
            item, default_model=request.model or self._default_model
        )

    async def stream(self, request: LLMRequest) -> AsyncIterator[StreamEvent]:
        """Yield deterministic StreamEvents representing the next scripted response."""
        response = await self.chat(request)
        async for event in iter_response_stream(response, chunk_size=self._chunk_size):
            yield event

    async def count_tokens(self, request: LLMRequest) -> int:
        """Estimate request tokens deterministically."""
        return estimate_request_tokens(request)


__all__ = [
    "MockMatcher",
    "MockProvider",
    "MockScriptExhaustedError",
    "iter_response_stream",
]
