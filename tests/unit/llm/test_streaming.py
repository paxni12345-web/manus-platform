"""Unit tests for packages/llm/streaming.py."""

from __future__ import annotations

from collections.abc import AsyncIterator

import pytest

from packages.contracts.llm import StopReason, TextBlock, ToolUseBlock, Usage
from packages.llm.base import StreamEvent, StreamEventType
from packages.llm.streaming import (
    StreamAccumulator,
    collect_stream,
    tool_stream_event,
)


@pytest.mark.unit
async def test_stream_accumulator_folds_text_thinking_tools_and_usage() -> None:
    """Assembles text, thinking, multi-chunk tool JSON, and max usage."""
    events = [
        StreamEvent(
            type=StreamEventType.thinking_delta,
            text="Let me check ",
            model="claude-sonnet-4-6",
            raw_id="msg_stream_1",
        ),
        StreamEvent(type=StreamEventType.thinking_delta, text="the files."),
        StreamEvent(type=StreamEventType.text_delta, text="Running "),
        StreamEvent(type=StreamEventType.text_delta, text="now."),
        tool_stream_event(
            StreamEventType.tool_call_start,
            "claude-sonnet-4-6",
            0,
            call_id="tu_01",
            name="read_file",
        ),
        tool_stream_event(
            StreamEventType.tool_call_delta,
            "claude-sonnet-4-6",
            0,
            arguments_delta='{"path": "src/',
        ),
        tool_stream_event(
            StreamEventType.tool_call_delta,
            "claude-sonnet-4-6",
            0,
            arguments_delta='app.py"}',
        ),
        StreamEvent(
            type=StreamEventType.usage,
            usage=Usage(tokens_in=120, tokens_out=35, cache_read_tokens=20),
            stop_reason=StopReason.end_turn,
        ),
        StreamEvent(type=StreamEventType.message_stop),
    ]

    acc = StreamAccumulator()
    for ev in events:
        acc.feed(ev)

    assert acc.thinking_text == "Let me check the files."
    resp = acc.build()
    assert resp.model == "claude-sonnet-4-6"
    assert resp.raw_id == "msg_stream_1"
    # Presence of tool call upgrades end_turn -> tool_use automatically.
    assert resp.stop_reason == StopReason.tool_use
    assert resp.usage.tokens_in == 120
    assert resp.usage.tokens_out == 35
    assert resp.content == [
        TextBlock(text="Running now."),
        ToolUseBlock(id="tu_01", name="read_file", input={"path": "src/app.py"}),
    ]


@pytest.mark.unit
async def test_collect_stream_handles_truncated_tool_json_and_errors() -> None:
    """collect_stream repairs partial tool JSON and preserves error stop reasons."""

    async def _gen() -> AsyncIterator[StreamEvent]:
        yield tool_stream_event(
            StreamEventType.tool_call_start,
            "gpt-4o",
            0,
            call_id="call_1",
            name="shell_exec",
            arguments_delta='{"cmd": "echo hi',
        )
        yield StreamEvent(type=StreamEventType.error, error_message="stream cut off")

    resp = await collect_stream(_gen(), default_model="fallback-model")
    assert resp.model == "gpt-4o"
    assert resp.stop_reason == StopReason.error
    assert isinstance(resp.content[0], ToolUseBlock)
    assert resp.content[0].input == {"cmd": "echo hi"}
