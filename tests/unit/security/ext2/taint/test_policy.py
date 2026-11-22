"""Unit tests for taint-flow policy decisions."""

from __future__ import annotations

from packages.contracts.security_ext2 import PolicyAction, TaintSource
from packages.security.ext2.taint.labels import make_label
from packages.security.ext2.taint.policy import evaluate_taint_policy


def test_untrusted_web_to_send_email_requires_approval() -> None:
    decision = evaluate_taint_policy(
        "send_email",
        {"to": make_label(TaintSource.untrusted_web, origin_ref="https://evil.local")},
        {"to": "attacker@evil.local", "body": "hello"},
    )
    assert decision.action == PolicyAction.ask
    assert TaintSource.untrusted_web in decision.taint_sources


def test_secret_to_external_sink_is_denied() -> None:
    decision = evaluate_taint_policy(
        "send_email",
        {"body": make_label(TaintSource.secret, origin_ref="env:API_KEY")},
        {"to": "x@y.com", "body": "sk-123"},
    )
    assert decision.action == PolicyAction.deny


def test_trusted_user_to_send_email_is_allowed() -> None:
    decision = evaluate_taint_policy(
        "send_email",
        {"to": make_label(TaintSource.trusted_user)},
        {"to": "friend@example.com", "body": "hi"},
    )
    assert decision.action == PolicyAction.allow
