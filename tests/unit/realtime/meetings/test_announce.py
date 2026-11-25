"""Unit tests for MeetingAnnouncer."""

from __future__ import annotations

import pytest

from packages.contracts.realtime import MeetingRecord
from packages.realtime.meetings.announce import MeetingAnnouncer


def test_meeting_announcer_enforces_announcement() -> None:
    announcer = MeetingAnnouncer()
    rec = MeetingRecord(
        platform="meet",
        organizer_user_id="user-1",
        announced_recording=False,
    )
    with pytest.raises(PermissionError):
        announcer.ensure_announced(rec)

    sent: list[str] = []
    updated = announcer.announce_join(rec, send_chat=sent.append, lang="th")
    assert len(sent) == 1
    assert "ถอดเสียง" in sent[0]
    announcer.ensure_announced(updated)
