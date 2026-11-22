"""Unit tests for sink classification invariant (all risk >= medium are sinks)."""

from __future__ import annotations

from packages.contracts.tool import RiskLevel
from packages.security.ext2.taint.sinks import SinkCategory, classify_sink
from packages.security.risk_classifier import classify_action_risk


def test_all_medium_and_high_risk_tools_are_classified_as_sinks() -> None:
    tools = [
        "send_email",
        "post_message",
        "share_file",
        "create_payment",
        "delete_file",
        "sandbox_exec",
        "memory_write",
        "deploy_app",
    ]
    for tool in tools:
        risk = classify_action_risk(tool).risk
        assert risk in (RiskLevel.medium, RiskLevel.high), tool
        sink = classify_sink(tool)
        assert sink is not None, f"Expected sink for {tool}"
        assert sink.risk in (RiskLevel.medium, RiskLevel.high)

    net_sink = classify_sink("web_fetch")
    assert net_sink is not None
    assert net_sink.category == SinkCategory.network_call


def test_low_risk_read_only_tool_is_not_a_sink() -> None:
    assert classify_sink("file_read") is None
    email_sink = classify_sink("send_email")
    assert email_sink is not None
    assert email_sink.category == SinkCategory.email
