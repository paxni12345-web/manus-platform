"""Mandatory meeting bot transcription/recording announcement."""

from __future__ import annotations

from collections.abc import Callable

from packages.contracts.realtime import MeetingRecord


class MeetingAnnouncer:
    """Enforces Rule #17: every meeting bot must announce transcription on join."""

    def build_announcement(self, bot_name: str = "Manus AI", lang: str = "th") -> str:
        """Return localized meeting transcription disclosure message."""
        if lang.lower().startswith("th"):
            return f"สวัสดีครับ {bot_name} เข้าร่วมประชุมเพื่อช่วยบันทึกและถอดเสียงการประชุมครับ"
        return f"Hello, {bot_name} has joined this meeting to transcribe and summarize."

    def announce_join(
        self,
        record: MeetingRecord,
        send_chat: Callable[[str], None],
        *,
        bot_name: str = "Manus AI",
        lang: str = "th",
    ) -> MeetingRecord:
        """Send mandatory disclosure chat message and mark announced_recording=True."""
        msg = self.build_announcement(bot_name=bot_name, lang=lang)
        send_chat(msg)
        return record.model_copy(update={"announced_recording": True})

    def ensure_announced(self, record: MeetingRecord) -> None:
        """Raise PermissionError if the meeting bot has not announced itself."""
        if not record.announced_recording:
            raise PermissionError(
                "Meeting bot compliance violation: recording not announced"
            )
