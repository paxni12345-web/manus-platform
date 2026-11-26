"""Unit tests for failed task diagnostic inspector."""

from __future__ import annotations

from decimal import Decimal

from packages.support_tools.task_inspector import (
    TaskFailureSnapshot,
    ToolCallTrace,
    inspect_failed_task,
)


def test_task_inspector_redacts_prompts_and_payloads_by_default() -> None:
    snap = TaskFailureSnapshot(
        task_id="task-99",
        owner_id="u-1",
        error_code="TOOL_TIMEOUT",
        user_prompt="Analyze confidential merger docs",
        events=("queued", "running", "failed"),
        tool_calls=(
            ToolCallTrace(
                tool_name="web_search",
                status="error",
                duration_ms=5000,
                cost_credits=Decimal("0.12"),
                raw_arguments='{"q":"secret"}',
                raw_output="sensitive output",
            ),
        ),
        total_cost_credits=Decimal("0.12"),
    )
    default_view = inspect_failed_task(snap)
    assert default_view.content_redacted is True
    assert "confidential" not in default_view.user_prompt
    assert "secret" not in default_view.tool_calls[0].arguments
    assert default_view.total_cost_credits == Decimal("0.12")

    permitted_view = inspect_failed_task(snap, scoped_content_permission=True)
    assert permitted_view.content_redacted is False
    assert permitted_view.user_prompt == "Analyze confidential merger docs"
