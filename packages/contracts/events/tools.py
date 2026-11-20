"""Tool execution, terminal streaming, browser frame, and file creation events.

Callers: ToolExecutor, sandbox computer stream handlers, events/union.py, and UI.
Constraints: ToolResultPayload.output_preview is strictly bounded to <= 4096 chars.
"""

from __future__ import annotations

from typing import Final, Literal

from pydantic import BaseModel, Field

from packages.contracts.common import JsonDict, StepId
from packages.contracts.events.base import BaseEvent, EventType
from packages.contracts.files import FileRef
from packages.contracts.tool import ToolError

MAX_OUTPUT_PREVIEW_CHARS: Final[int] = 4096


def truncate_output_preview(
    text: str, max_chars: int = MAX_OUTPUT_PREVIEW_CHARS
) -> str:
    """Truncate tool output text to stay within max_chars for SSE event previews."""
    if max_chars <= 0:
        raise ValueError("max_chars must be strictly positive")
    if len(text) <= max_chars:
        return text
    if max_chars <= 3:
        return text[:max_chars]
    return f"{text[: max_chars - 3]}..."


class ToolCall(BaseModel):
    """Payload emitted immediately before executing a tool step."""

    step_id: StepId
    tool: str = Field(min_length=1)
    args_preview: JsonDict = Field(default_factory=dict)


class ToolResultPayload(BaseModel):
    """Payload emitted after a tool step finishes with bounded output preview."""

    step_id: StepId
    ok: bool
    output_preview: str = Field(default="", max_length=MAX_OUTPUT_PREVIEW_CHARS)
    artifacts: list[FileRef] = Field(default_factory=list)
    error: ToolError | None = None


class TerminalOutput(BaseModel):
    """Payload streaming stdout/stderr chunks from a sandbox PTY session."""

    session_id: str = Field(min_length=1)
    chunk: str
    stream: Literal["stdout", "stderr"] = "stdout"


class BrowserFrame(BaseModel):
    """Payload emitted when the sandbox browser captures a new viewport frame."""

    image_ref: str = Field(min_length=1)
    url: str
    title: str = ""


class FileCreated(BaseModel):
    """Payload emitted when a tool creates or updates a workspace file."""

    file_ref: FileRef


class ToolCallEvent(BaseEvent):
    """Tool event emitted at the start of a tool invocation."""

    type: Literal[EventType.tool_call] = EventType.tool_call
    payload: ToolCall


class ToolResultEvent(BaseEvent):
    """Tool event emitted upon completion of a tool invocation."""

    type: Literal[EventType.tool_result] = EventType.tool_result
    payload: ToolResultPayload


class TerminalOutputEvent(BaseEvent):
    """Tool event streaming sandbox terminal output."""

    type: Literal[EventType.terminal_output] = EventType.terminal_output
    payload: TerminalOutput


class BrowserFrameEvent(BaseEvent):
    """Tool event carrying a live browser screenshot reference."""

    type: Literal[EventType.browser_frame] = EventType.browser_frame
    payload: BrowserFrame


class FileCreatedEvent(BaseEvent):
    """Tool event announcing a newly created workspace file."""

    type: Literal[EventType.file_created] = EventType.file_created
    payload: FileCreated


__all__ = [
    "MAX_OUTPUT_PREVIEW_CHARS",
    "BrowserFrame",
    "BrowserFrameEvent",
    "FileCreated",
    "FileCreatedEvent",
    "TerminalOutput",
    "TerminalOutputEvent",
    "ToolCall",
    "ToolCallEvent",
    "ToolResultEvent",
    "ToolResultPayload",
    "truncate_output_preview",
]
