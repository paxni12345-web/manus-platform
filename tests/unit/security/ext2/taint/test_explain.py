"""Unit tests for human-readable, secret-safe taint explanations."""

from __future__ import annotations

from packages.contracts.security_ext2 import PolicyAction, TaintSource
from packages.security.ext2.taint.explain import explain_taint_decision
from packages.security.ext2.taint.labels import make_label


def test_explanation_is_readable_and_scrubs_secrets() -> None:
    lbl = make_label(
        TaintSource.untrusted_web,
        origin_ref="https://example.com?api_key=sk-1234567890abcdef1234567890",
    )
    msg = explain_taint_decision("send_email", PolicyAction.ask, lbl)
    assert "send_email" in msg
    assert "untrusted web" in msg.lower()
    assert "sk-1234567890abcdef" not in msg
