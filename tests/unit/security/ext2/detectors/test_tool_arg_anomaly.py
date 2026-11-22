"""Unit tests for baseline-driven tool argument anomaly detector."""

from __future__ import annotations

from packages.security.ext2.detectors.tool_arg_anomaly import (
    ToolBaseline,
    detect_arg_anomaly,
)


def test_tool_arg_anomaly_learns_baseline_and_flags_deviations() -> None:
    baseline = ToolBaseline()
    baseline.observe("send_email", {"to": "team@corp.local", "body": "Daily status ok"})
    baseline.observe("send_email", {"to": "ops@corp.local", "body": "All green"})

    normal = detect_arg_anomaly(
        "send_email", {"to": "pm@corp.local", "body": "Weekly update"}, baseline
    )
    assert normal.anomalous is False

    anomalous = detect_arg_anomaly(
        "send_email",
        {"to": "exfil@unknown.org", "body": "x" * 2000, "bcc": "spy@evil.org"},
        baseline,
    )
    assert anomalous.anomalous is True
    assert "payload_size_spike" in anomalous.reasons
    assert "new_destination:unknown.org" in anomalous.reasons
