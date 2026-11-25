"""Unit tests for CallRecordingController consent + announcement invariant."""

from __future__ import annotations

import pytest

from packages.contracts.realtime import (
    CallDirection,
    CallRecord,
    RecordingConsentStatus,
)
from packages.realtime.telephony.recording import CallRecordingController


def test_recording_blocked_without_announcement_and_consent() -> None:
    rec = CallRecord(
        direction=CallDirection.inbound,
        from_ref="+66811111111",
        to_ref="+6622222222",
    )
    assert rec.consent == RecordingConsentStatus.denied
    ctrl = CallRecordingController(rec)

    # No announcement and no consent -> blocked
    with pytest.raises(PermissionError):
        ctrl.start_recording()

    # Consent granted, but no announcement -> still blocked
    ctrl.grant_consent()
    with pytest.raises(PermissionError):
        ctrl.start_recording()

    # Announcement played + consent granted -> allowed
    msg = ctrl.announce_recording("th")
    assert "บันทึก" in msg
    ctrl.start_recording()
    ctrl.write_audio(b"\x01\x02")
    assert ctrl.recorded_bytes() == b"\x01\x02"
