"""Unit tests for ZoomMeetingBot invite authorization."""

from __future__ import annotations

import pytest

from packages.realtime.meetings.bot_base import MeetingInvite
from packages.realtime.meetings.zoom_bot import ZoomMeetingBot


def test_zoom_bot_refuses_uninvited_or_unauthorized_join() -> None:
    bot = ZoomMeetingBot()
    with pytest.raises(PermissionError):
        bot.join(
            MeetingInvite(
                meeting_url="https://zoom.us/j/123456",
                organizer_user_id="user-1",
                authorized=False,
                invite_token="tok-1",
            )
        )
    with pytest.raises(PermissionError):
        bot.join(
            MeetingInvite(
                meeting_url="https://zoom.us/j/123456",
                organizer_user_id="user-1",
                authorized=True,
                invite_token=None,
            )
        )

    rec = bot.join(
        MeetingInvite(
            meeting_url="https://zoom.us/j/123456",
            organizer_user_id="user-1",
            authorized=True,
            invite_token="signed-invite-123",
        )
    )
    assert rec.platform == "zoom"
    assert rec.announced_recording is True
    assert len(bot.get_chat_log(rec.meeting_id)) == 1
