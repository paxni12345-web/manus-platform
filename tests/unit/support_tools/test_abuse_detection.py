"""Unit tests for abuse detection heuristics."""

from __future__ import annotations

from decimal import Decimal

from packages.support_tools.abuse_detection import AbuseTelemetry, detect_abuse


def test_detects_signup_burst_credit_abuse_and_connector_spam() -> None:
    abusive = AbuseTelemetry(
        subject_id="u-spam",
        signups_from_ip_24h=8,
        free_credits_consumed=Decimal("250"),
        free_credit_cap=Decimal("100"),
        connector_messages_per_min=90,
        bounce_or_spam_reports=4,
    )
    res = detect_abuse(abusive)
    assert res.flagged is True
    assert res.severity == "high"
    assert "rapid_multi_signup" in res.signals
    assert "free_credit_overuse" in res.signals
    assert "connector_spam" in res.signals

    clean = detect_abuse(AbuseTelemetry(subject_id="u-ok"))
    assert clean.flagged is False
    assert clean.severity == "none"
