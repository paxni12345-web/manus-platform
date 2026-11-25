"""Call recording controller enforcing Rule #17 consent and announcement."""

from __future__ import annotations

from packages.contracts.realtime import CallRecord, RecordingConsentStatus


class CallRecordingController:
    """Enforces zero recording without explicit consent AND recording announcement."""

    def __init__(self, record: CallRecord) -> None:
        self._record = record
        self._recording_announced = False
        self._is_recording = False
        self._chunks: list[bytes] = []

    @property
    def is_recording(self) -> bool:
        """Return True if call recording is actively capturing audio."""
        return self._is_recording

    def announce_recording(self, lang: str = "th") -> str:
        """Mark recording announcement as played and return announcement text."""
        self._recording_announced = True
        if lang.lower().startswith("th"):
            return "สายนี้กำลังจะถูกบันทึกเพื่อการบริการและความปลอดภัยครับ"
        return "This call will be recorded for quality and compliance purposes."

    def grant_consent(self) -> CallRecord:
        """Record explicit participant consent to call recording."""
        self._record = self._record.model_copy(
            update={"consent": RecordingConsentStatus.granted}
        )
        return self._record

    def revoke_consent(self) -> CallRecord:
        """Revoke consent and stop any active recording."""
        self._record = self._record.model_copy(
            update={"consent": RecordingConsentStatus.revoked}
        )
        self._is_recording = False
        return self._record

    def start_recording(self) -> None:
        """Start recording ONLY if consent is granted and announcement was played."""
        if not self._recording_announced:
            raise PermissionError("Cannot record call before playing announcement")
        if self._record.consent != RecordingConsentStatus.granted:
            raise PermissionError("Cannot record call without explicit consent")
        self._is_recording = True

    def write_audio(self, pcm: bytes) -> None:
        """Buffer recorded audio only when recording is active."""
        if not self._is_recording:
            raise PermissionError("Recording is not active")
        self._chunks.append(pcm)

    def recorded_bytes(self) -> bytes:
        """Return captured recording bytes."""
        return b"".join(self._chunks)
