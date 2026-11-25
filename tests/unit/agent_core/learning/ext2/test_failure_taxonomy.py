"""Unit tests for failure_taxonomy covering all canonical failure categories."""

from __future__ import annotations

import pytest

from packages.agent_core.learning.ext2.failure_taxonomy import classify_failure
from packages.contracts.learning import FailureCategory


@pytest.mark.parametrize(
    ("trace", "expected"),
    [
        (
            {"error": "Element not found for selector #submit"},
            FailureCategory.element_not_found,
        ),
        (
            {
                "steps": [
                    {"tool": "browser", "action": "click"},
                    {"tool": "browser", "action": "click"},
                    {"tool": "browser", "action": "click"},
                ]
            },
            FailureCategory.loop_same_action,
        ),
        (
            {"reason": "Misinterpreted goal: produced CSV instead of PDF"},
            FailureCategory.misinterpreted_goal,
        ),
        (
            {"error": "Wrong tool selected for spreadsheet edit"},
            FailureCategory.wrong_tool_selected,
        ),
        (
            {"reason": "Insufficient info provided by user"},
            FailureCategory.insufficient_info,
        ),
        (
            {"error": "Pydantic schema validation error on field amount"},
            FailureCategory.schema_validation,
        ),
        (
            {"error": "Sandbox execution timed out after 60s"},
            FailureCategory.timeout_exceeded,
        ),
        (
            {"error": "403 Forbidden: permission denied"},
            FailureCategory.permission_denied,
        ),
        (
            {"error": "503 Service Unavailable network reset"},
            FailureCategory.network_transient,
        ),
        (
            {"error": "Token budget exhausted at step 40"},
            FailureCategory.budget_exhausted,
        ),
    ],
)
def test_classify_failure_all_categories(
    trace: dict[str, object], expected: FailureCategory
) -> None:
    record = classify_failure(trace)
    assert record.category == expected
    assert 0.0 <= record.confidence <= 1.0
    assert len(record.lesson_hint) >= 4
