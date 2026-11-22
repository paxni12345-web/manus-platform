"""Unit tests for packages/agent_core/safety/pii_guard.py."""

from __future__ import annotations

from packages.agent_core.safety.pii_guard import scan_outbound_payload


def test_pii_guard_flags_secrets_and_thai_id() -> None:
    res = scan_outbound_payload(
        "Here is ID 1-1004-00123-45-6 and key sk-1234567890abcdef1234"
    )
    assert res.clean is False
    assert res.requires_confirmation is True
    cats = {f.category for f in res.findings}
    assert "THAI_NATIONAL_ID" in cats
    assert "API_KEY" in cats

    clean = scan_outbound_payload("Quarterly summary is attached for review.")
    assert clean.clean is True
