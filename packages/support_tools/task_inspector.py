"""Failed task diagnostic inspector (events, tool calls, costs) with redaction.

Callers: Support engineers debugging failed user tasks.
Constraints: Hides sensitive prompts/payloads by default unless scoped permission set.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

_REDACTED = "[REDACTED]"


@dataclass(frozen=True, slots=True)
class ToolCallTrace:
    """Single tool invocation trace inside a task."""

    tool_name: str
    status: str
    duration_ms: int
    cost_credits: Decimal
    raw_arguments: str = ""
    raw_output: str = ""


@dataclass(frozen=True, slots=True)
class TaskFailureSnapshot:
    """Raw failed task snapshot before support redaction."""

    task_id: str
    owner_id: str
    error_code: str
    user_prompt: str
    events: tuple[str, ...]
    tool_calls: tuple[ToolCallTrace, ...]
    total_cost_credits: Decimal


@dataclass(frozen=True, slots=True)
class InspectedToolCall:
    """Support-safe tool call view."""

    tool_name: str
    status: str
    duration_ms: int
    cost_credits: Decimal
    arguments: str
    output: str


@dataclass(frozen=True, slots=True)
class InspectedTaskReport:
    """Support diagnostic report with sensitive content redacted by default."""

    task_id: str
    owner_id: str
    error_code: str
    user_prompt: str
    events: tuple[str, ...]
    tool_calls: tuple[InspectedToolCall, ...]
    total_cost_credits: Decimal
    content_redacted: bool


def inspect_failed_task(
    snapshot: TaskFailureSnapshot,
    *,
    scoped_content_permission: bool = False,
) -> InspectedTaskReport:
    """Build a diagnostic report, redacting prompts and tool payloads by default."""
    prompt = snapshot.user_prompt if scoped_content_permission else _REDACTED
    inspected_calls = tuple(
        InspectedToolCall(
            tool_name=tc.tool_name,
            status=tc.status,
            duration_ms=tc.duration_ms,
            cost_credits=tc.cost_credits,
            arguments=tc.raw_arguments if scoped_content_permission else _REDACTED,
            output=tc.raw_output if scoped_content_permission else _REDACTED,
        )
        for tc in snapshot.tool_calls
    )
    return InspectedTaskReport(
        task_id=snapshot.task_id,
        owner_id=snapshot.owner_id,
        error_code=snapshot.error_code,
        user_prompt=prompt,
        events=snapshot.events,
        tool_calls=inspected_calls,
        total_cost_credits=snapshot.total_cost_credits,
        content_redacted=not scoped_content_permission,
    )


__all__ = [
    "InspectedTaskReport",
    "InspectedToolCall",
    "TaskFailureSnapshot",
    "ToolCallTrace",
    "inspect_failed_task",
]
