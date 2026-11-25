"""Microsoft Teams meeting bot adapter enforcing authorization and announcement."""

from __future__ import annotations

from packages.contracts.realtime import MeetingRecord, TranscriptSegment
from packages.realtime.meetings.announce import MeetingAnnouncer
from packages.realtime.meetings.bot_base import MeetingInvite


class TeamsMeetingBot:
    """Joins Microsoft Teams meetings with explicit invite authorization."""

    platform: str = "teams"

    def __init__(self, announcer: MeetingAnnouncer | None = None) -> None:
        self._announcer = announcer or MeetingAnnouncer()
        self._records: dict[str, MeetingRecord] = {}
        self._chat_log: dict[str, list[str]] = {}
        self._transcripts: dict[str, list[TranscriptSegment]] = {}

    def join(self, invite: MeetingInvite) -> MeetingRecord:
        """Join Microsoft Teams meeting if authorized and invited."""
        if not invite.authorized or not (invite.invite_token or "").strip():
            raise PermissionError(
                "Teams bot refused to join: explicit invite and authorization required"
            )
        record = MeetingRecord(
            platform="teams",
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
        """Leave the Microsoft Teams meeting."""
        self._records.pop(meeting_id, None)

    def on_transcript(self, segment: TranscriptSegment) -> None:
        """Record a transcript segment."""
        self._transcripts.setdefault(segment.session_id, []).append(segment)

    def send_chat(self, meeting_id: str, message: str) -> None:
        """Post a chat message into Microsoft Teams."""
        self._chat_log.setdefault(meeting_id, []).append(message)
