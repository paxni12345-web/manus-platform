"""Zoom meeting bot enforcing Rule #17 explicit invite/authorization."""

from __future__ import annotations

from packages.contracts.realtime import MeetingRecord, TranscriptSegment
from packages.realtime.meetings.announce import MeetingAnnouncer
from packages.realtime.meetings.bot_base import MeetingInvite


class ZoomMeetingBot:
    """Joins Zoom meetings ONLY with explicit user authorization and invite token."""

    platform: str = "zoom"

    def __init__(self, announcer: MeetingAnnouncer | None = None) -> None:
        self._announcer = announcer or MeetingAnnouncer()
        self._records: dict[str, MeetingRecord] = {}
        self._chat_log: dict[str, list[str]] = {}
        self._transcripts: dict[str, list[TranscriptSegment]] = {}

    def join(self, invite: MeetingInvite) -> MeetingRecord:
        """Join Zoom meeting if authorized and invited; else raise PermissionError."""
        if not invite.authorized or not (invite.invite_token or "").strip():
            raise PermissionError(
                "Zoom bot refused to join: invite and user authorization required"
            )
        record = MeetingRecord(
            platform="zoom",
            organizer_user_id=invite.organizer_user_id,
            announced_recording=False,
        )
        record = self._announcer.announce_join(
            record,
            send_chat=lambda msg: self.send_chat(record.meeting_id, msg),
            lang=invite.lang,
        )
        self._records[record.meeting_id] = record
        return record

    def leave(self, meeting_id: str) -> None:
        """Leave the Zoom meeting."""
        self._records.pop(meeting_id, None)

    def on_transcript(self, segment: TranscriptSegment) -> None:
        """Record a transcript segment for the meeting."""
        self._transcripts.setdefault(segment.session_id, []).append(segment)

    def send_chat(self, meeting_id: str, message: str) -> None:
        """Send a chat message to the Zoom meeting."""
        self._chat_log.setdefault(meeting_id, []).append(message)

    def get_chat_log(self, meeting_id: str) -> list[str]:
        """Return chat messages sent by the bot in meeting_id."""
        return list(self._chat_log.get(meeting_id, []))
