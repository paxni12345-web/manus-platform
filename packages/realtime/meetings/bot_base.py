"""Base meeting bot protocol and authorized invite model."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from packages.contracts.realtime import MeetingRecord, TranscriptSegment


@dataclass(frozen=True, slots=True)
class MeetingInvite:
    """Explicit meeting invitation and user authorization proof."""

    meeting_url: str
    organizer_user_id: str
    authorized: bool = False
    invite_token: str | None = None
    lang: str = "th"


@runtime_checkable
class MeetingBot(Protocol):
    """Protocol implemented by Zoom, Google Meet, and Microsoft Teams bots."""

    platform: str

    def join(self, invite: MeetingInvite) -> MeetingRecord:
        """Join an authorized meeting and return its MeetingRecord."""
        ...

    def leave(self, meeting_id: str) -> None:
        """Leave the active meeting."""
        ...

    def on_transcript(self, segment: TranscriptSegment) -> None:
        """Ingest a transcript segment from the meeting."""
        ...

    def send_chat(self, meeting_id: str, message: str) -> None:
        """Send a chat message into the meeting."""
        ...
