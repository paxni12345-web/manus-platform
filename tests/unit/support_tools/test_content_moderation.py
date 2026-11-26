"""Unit tests for content moderation queue, decisions, and appeals."""

from __future__ import annotations

from packages.support_tools.content_moderation import (
    ContentModerationPipeline,
    ModerationStatus,
)


def test_moderation_decision_and_appeal_timeline() -> None:
    pipe = ContentModerationPipeline()
    case = pipe.enqueue(
        content_id="skill-123",
        reporter_id="user-r",
        reason="Suspected phishing template",
    )
    pipe.decide(case.case_id, remove=True, moderator_id="mod-1", note="Removed")
    pipe.submit_appeal(
        case.case_id,
        appellant_id="creator-1",
        argument="Legitimate demo template",
    )
    resolved = pipe.resolve_appeal(
        case.case_id,
        grant=True,
        reviewer_id="lead-mod",
        note="Restored after review",
    )
    assert resolved.status == ModerationStatus.appeal_granted
    assert [ev.status for ev in resolved.timeline] == [
        ModerationStatus.queued,
        ModerationStatus.removed,
        ModerationStatus.appealed,
        ModerationStatus.appeal_granted,
    ]
