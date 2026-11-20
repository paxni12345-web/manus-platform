"""Unit tests for tool execution, terminal, browser frame, and file events.

Target: packages/contracts/events/tools.py.
Constraints: Enforces ToolResultPayload.output_preview <= 4096 characters.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from packages.contracts.common import (
    new_event_id,
    new_file_id,
    new_step_id,
    new_task_id,
    utc_now,
)
from packages.contracts.events.tools import (
    MAX_OUTPUT_PREVIEW_CHARS,
    BrowserFrame,
    BrowserFrameEvent,
    FileCreated,
    FileCreatedEvent,
    TerminalOutput,
    TerminalOutputEvent,
    ToolCall,
    ToolCallEvent,
    ToolResultEvent,
    ToolResultPayload,
    truncate_output_preview,
)
from packages.contracts.files import FileRef


def test_tool_result_payload_enforces_output_preview_limit() -> None:
    """output_preview accepts <= 4096 chars and rejects anything larger."""
    sid = new_step_id()
    ok_payload = ToolResultPayload(
        step_id=sid,
        ok=True,
        output_preview="x" * MAX_OUTPUT_PREVIEW_CHARS,
    )
    assert len(ok_payload.output_preview) == MAX_OUTPUT_PREVIEW_CHARS

    with pytest.raises(ValidationError):
        ToolResultPayload(
            step_id=sid,
            ok=True,
            output_preview="x" * (MAX_OUTPUT_PREVIEW_CHARS + 1),
        )

    truncated = truncate_output_preview("a" * 5000)
    assert len(truncated) == MAX_OUTPUT_PREVIEW_CHARS
    assert truncated.endswith("...")


def test_all_five_tool_and_computer_events_round_trip() -> None:
    """All 5 tool/computer event models round-trip cleanly via JSON."""
    tid = new_task_id()
    sid = new_step_id()
    ts = utc_now()
    fref = FileRef(
        id=new_file_id(),
        task_id=tid,
        path="primes.txt",
        mime="text/plain",
        size=100,
        storage_key="tasks/1/primes.txt",
    )

    events = [
        ToolCallEvent(
            id=new_event_id(),
            task_id=tid,
            seq=1,
            ts=ts,
            payload=ToolCall(
                step_id=sid, tool="shell_exec", args_preview={"cmd": "ls"}
            ),
        ),
        ToolResultEvent(
            id=new_event_id(),
            task_id=tid,
            seq=2,
            ts=ts,
            payload=ToolResultPayload(
                step_id=sid, ok=True, output_preview="primes.txt", artifacts=[fref]
            ),
        ),
        TerminalOutputEvent(
            id=new_event_id(),
            task_id=tid,
            seq=3,
            ts=ts,
            payload=TerminalOutput(
                session_id="pty-1", chunk="hello\n", stream="stdout"
            ),
        ),
        BrowserFrameEvent(
            id=new_event_id(),
            task_id=tid,
            seq=4,
            ts=ts,
            payload=BrowserFrame(
                image_ref="frames/1.jpg",
                url="https://example.com",
                title="Example Domain",
            ),
        ),
        FileCreatedEvent(
            id=new_event_id(),
            task_id=tid,
            seq=5,
            ts=ts,
            payload=FileCreated(file_ref=fref),
        ),
    ]
    for evt in events:
        reloaded = type(evt).model_validate_json(evt.model_dump_json())
        assert reloaded == evt
