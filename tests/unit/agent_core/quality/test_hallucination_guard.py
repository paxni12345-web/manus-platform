"""Unit tests for packages/agent_core/quality/hallucination_guard.py."""

from __future__ import annotations

from packages.agent_core.quality.hallucination_guard import detect_ungrounded_entities


def test_hallucination_guard_catches_invented_numbers_and_urls() -> None:
    tool_outputs = ["Total revenue was 1250000 THB from https://api.example.com/q4"]
    bad_resp = "Revenue was 9999999 THB from https://fake.example.com/report."
    report = detect_ungrounded_entities(bad_resp, tool_outputs)
    assert report.ok is False
    assert "9999999" in report.ungrounded_numbers
    assert "https://fake.example.com/report" in report.ungrounded_urls

    good_resp = "Revenue was 1250000 THB (source: https://api.example.com/q4)."
    assert detect_ungrounded_entities(good_resp, tool_outputs).ok is True
