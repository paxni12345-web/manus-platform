"""Unit tests for privacy-preserving user timeline viewer."""

from __future__ import annotations

from datetime import UTC, datetime

from packages.support_tools.user_timeline import (
    RawTimelineEvent,
    TimelineEventKind,
    build_user_timeline,
)


def test_user_timeline_redacts_sensitive_content_by_default() -> None:
    t0 = datetime(2026, 6, 1, 10, 0, tzinfo=UTC)
    events = [
        RawTimelineEvent(
            event_id="ev-1",
            user_id="u-1",
            kind=TimelineEventKind.task,
            occurred_at=t0,
            summary="Task started",
            sensitive_content="My secret API key is sk-live-123",
        )
    ]
    masked = build_user_timeline(events)
    assert masked[0].redacted is True
    assert "sk-live-123" not in masked[0].content

    unmasked = build_user_timeline(events, allow_sensitive_content=True)
    assert unmasked[0].redacted is False
    assert "sk-live-123" in unmasked[0].content
