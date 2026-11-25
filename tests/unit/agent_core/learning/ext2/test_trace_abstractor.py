"""Unit tests for trace_abstractor verifying PII removal and readability."""

from __future__ import annotations

from packages.agent_core.learning.ext2.privacy_scrub import contains_pii
from packages.agent_core.learning.ext2.trace_abstractor import abstract_trace


def test_abstract_trace_strips_pii_and_preserves_steps() -> None:
    raw = {
        "task_id": "task_123",
        "goal": "Email invoice to finance@example.com for acct 1234567890",
        "steps": [
            {
                "action": "fetch_report",
                "tool": "http_fetch",
                "outcome": "ok",
                "note": "Downloaded from https://internal.local/report?token=sk-abcdef12345678",
            },
            {
                "action": "send_summary",
                "tool": "mailer",
                "outcome": "ok",
                "note": "Sent to 081-234-5678",
            },
        ],
    }

    abstracted = abstract_trace(raw)
    assert abstracted.task_id == "task_123"
    assert len(abstracted.steps) == 2
    assert not contains_pii(abstracted.goal_summary)
    for step in abstracted.steps:
        assert not contains_pii(step.action)
        assert not contains_pii(step.note)
    assert abstracted.steps[0].tool == "http_fetch"
