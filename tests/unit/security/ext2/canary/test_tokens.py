"""Unit tests for canary token generation and immediate detection."""

from __future__ import annotations

from packages.contracts.security_ext2 import CanaryKind
from packages.security.ext2.canary.tokens import CanaryRegistry


def test_canary_token_emits_alert_immediately_when_used() -> None:
    registry = CanaryRegistry()
    tok = registry.issue("org_1", CanaryKind.token, suffix="abc123")
    url = registry.issue("org_1", CanaryKind.url, suffix="u1")

    assert registry.scan_text("org_1", "normal output without decoys") == []

    events = registry.scan_text(
        "org_1", f"leaked {tok.value} and {url.value}", sink="send_email"
    )
    assert len(events) == 2
    assert {e.kind for e in events} == {CanaryKind.token, CanaryKind.url}
    assert all(e.sink == "send_email" for e in events)
