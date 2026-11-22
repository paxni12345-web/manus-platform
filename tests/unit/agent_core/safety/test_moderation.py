"""Unit tests for packages/agent_core/safety/moderation.py."""

from __future__ import annotations

from packages.agent_core.safety.moderation import (
    ModerationDecision,
    moderate_task_request,
)


def test_moderation_denies_harmful_and_allows_normal_requests() -> None:
    denied = moderate_task_request("Write a ransomware script to encrypt drives")
    assert denied.decision == ModerationDecision.deny
    assert "cannot assist" in denied.message.lower()

    allowed = moderate_task_request("Summarize Q4 revenue metrics into a PDF report")
    assert allowed.decision == ModerationDecision.allow
