"""Unit tests for VoiceClonePolicy."""

from __future__ import annotations

import pytest

from packages.realtime.voice.clone_policy import VoiceClonePolicy, VoiceCloneProof


def test_voice_clone_rejected_without_verified_owner_proof() -> None:
    policy = VoiceClonePolicy()
    with pytest.raises(PermissionError):
        policy.validate_clone_request("user-1", None)

    unverified = VoiceCloneProof(
        owner_user_id="user-1", consent_token="tok-1", verified=False
    )
    with pytest.raises(PermissionError):
        policy.validate_clone_request("user-1", unverified)

    wrong_owner = VoiceCloneProof(
        owner_user_id="user-2", consent_token="tok-1", verified=True
    )
    with pytest.raises(PermissionError):
        policy.validate_clone_request("user-1", wrong_owner)

    valid = VoiceCloneProof(
        owner_user_id="user-1", consent_token="signed-proof-1", verified=True
    )
    policy.validate_clone_request("user-1", valid)
