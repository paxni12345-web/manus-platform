"""Unit tests for VoiceConsentManager."""

from __future__ import annotations

import pytest

from packages.contracts.realtime import RecordingConsentStatus
from packages.realtime.voice.consent import (
    ConsentState,
    OrgConsentPolicy,
    VoiceConsentManager,
)


def test_consent_defaults_to_denied_and_blocks_recording() -> None:
    mgr = VoiceConsentManager()
    state = ConsentState()
    assert state.status == RecordingConsentStatus.denied
    assert mgr.can_record(state) is False
    with pytest.raises(PermissionError):
        mgr.require_recording_allowed(state)

    mgr.grant(state, proof_ref="user-click-1")
    # Still blocked until announced!
    assert mgr.can_record(state) is False

    mgr.mark_announced(state)
    assert mgr.can_record(state, OrgConsentPolicy()) is True

    mgr.revoke(state)
    assert mgr.can_record(state) is False
