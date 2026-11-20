"""Stream event accumulator, collector, and shared event builders.

Callers: Anthropic, Gemini, OpenAI-compat providers, and client streaming loops.
Constraints: Preserves text/tool deltas and repairs partial tool JSON on completion.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass, field

from packages.contracts.llm import (
    ContentBlock,
    LLMResponse,
    StopReason,
    TextBlock,
    ToolUseBlock,
    Usage,
)
from packages.llm.base import StreamEvent, StreamEventType
from packages.llm.response_parser import repair_json_args

_ET = StreamEventType
_USAGE_KEYS = ("tokens_in", "tokens_out", "cache_read_tokens", "cache_write_tokens")


@dataclass
class _ToolBuf:
    index: int
    call_id: str
    name: str
    args: list[str] = field(default_factory=list)


class StreamAccumulator:
    """Fold incremental StreamEvents into a complete canonical LLMResponse."""

    def __init__(self) -> None:
        self._text: list[str] = []
        self._thinking: list[str] = []
        self._tools: dict[int, _ToolBuf] = {}
        self._usage = [0, 0, 0, 0]
        self._stop: StopReason | None = None
        self._model: str | None = None
        self._raw_id: str | None = None

    @property
    def thinking_text(self) -> str:
        """Return any thinking deltas captured during streaming."""
        return "".join(self._thinking)

    def _feed_tool(self, ev: StreamEvent) -> None:
        cid = ev.tool_call_id or f"tool_{ev.index}"
        buf = self._tools.setdefault(
            ev.index, _ToolBuf(ev.index, cid, ev.tool_name or "")
        )
        buf.call_id = ev.tool_call_id or buf.call_id
        buf.name = ev.tool_name or buf.name
        if ev.arguments_delta:
            buf.args.append(ev.arguments_delta)

    def feed(self, event: StreamEvent) -> None:
        """Incorporate a single StreamEvent into the accumulator state."""
        self._model = event.model or self._model
        self._raw_id = event.raw_id or self._raw_id
        et = event.type
        if et == _ET.text_delta:
            self._text.append(event.text)
        elif et == _ET.thinking_delta:
            self._thinking.append(event.text)
        elif et in (_ET.tool_call_start, _ET.tool_call_delta):
            self._feed_tool(event)
        elif et in (_ET.usage, _ET.message_stop):
            if (u := event.usage) is not None:
                for i, k in enumerate(_USAGE_KEYS):
                    self._usage[i] = max(self._usage[i], int(getattr(u, k)))
            self._stop = event.stop_reason or self._stop
        elif et == _ET.error:
            self._stop = StopReason.error

    def build(self, default_model: str = "unknown") -> LLMResponse:
        """Assemble accumulated deltas and usage into a finalized LLMResponse."""
        blocks: list[ContentBlock] = []
        if t := "".join(self._text):
            blocks.append(TextBlock(text=t))
        ordered = [self._tools[i] for i in sorted(self._tools)]
        for b in ordered:
            parsed = repair_json_args("".join(b.args))
            blocks.append(ToolUseBlock(id=b.call_id, name=b.name, input=parsed))
        reason = self._stop or (StopReason.tool_use if ordered else StopReason.end_turn)
        if reason == StopReason.end_turn and ordered:
            reason = StopReason.tool_use
        u_kw = dict(zip(_USAGE_KEYS, self._usage, strict=True))
        return LLMResponse(
            content=blocks,
            stop_reason=reason,
            usage=Usage(**u_kw),
            model=self._model or default_model,
            raw_id=self._raw_id,
        )


async def collect_stream(
    events: AsyncIterator[StreamEvent], *, default_model: str = "unknown"
) -> LLMResponse:
    """Drain an AsyncIterator[StreamEvent] and return the accumulated LLMResponse."""
    acc = StreamAccumulator()
    async for event in events:
        acc.feed(event)
    return acc.build(default_model=default_model)


def tool_stream_event(
    event_type: StreamEventType,
    model: str,
    index: int,
    *,
    call_id: str | None = None,
    name: str | None = None,
    arguments_delta: str = "",
    raw_id: str | None = None,
) -> StreamEvent:
    """Construct a normalized tool-call StreamEvent."""
    return StreamEvent(
        type=event_type,
        index=index,
        tool_call_id=call_id,
        tool_name=name,
        arguments_delta=arguments_delta,
        model=model,
        raw_id=raw_id,
    )


__all__ = ["StreamAccumulator", "collect_stream", "tool_stream_event"]
