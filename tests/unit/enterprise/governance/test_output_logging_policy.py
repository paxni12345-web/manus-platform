"""Unit tests for prompt/output logging policy."""

from __future__ import annotations

from datetime import UTC, datetime

from packages.enterprise.governance import (
    OutputLoggingController,
    OutputLoggingPolicy,
)


def test_zero_content_logged_when_disabled() -> None:
    ctrl = OutputLoggingController()
    policy = OutputLoggingPolicy(
        org_id="org-1", log_prompts=False, log_outputs=False, retention_days=0
    )
    rec = ctrl.build_log_record(
        policy,
        "req-1",
        "claude-3-7-sonnet",
        prompt_text="confidential prompt",
        output_text="confidential output",
        now=datetime(2026, 5, 1, tzinfo=UTC),
    )
    assert rec.prompt_text is None
    assert rec.output_text is None
    assert rec.content_logged is False
    assert rec.expires_at is None


def test_content_logged_with_retention_when_enabled() -> None:
    ctrl = OutputLoggingController()
    policy = OutputLoggingPolicy(
        org_id="org-1", log_prompts=True, log_outputs=True, retention_days=14
    )
    t0 = datetime(2026, 5, 1, tzinfo=UTC)
    rec = ctrl.build_log_record(
        policy,
        "req-2",
        "claude-3-7-sonnet",
        prompt_text="hello",
        output_text="world",
        now=t0,
    )
    assert rec.prompt_text == "hello"
    assert rec.output_text == "world"
    assert rec.content_logged is True
    assert rec.expires_at is not None
    assert (rec.expires_at - t0).days == 14
