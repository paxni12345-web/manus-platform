"""Security test: voice cloning is blocked without verified owner consent."""

from __future__ import annotations

import pytest

from packages.realtime.voice.clone_policy import VoiceClonePolicy, VoiceCloneProof


@pytest.mark.security
def test_voice_clone_rejects_missing_or_unverified_proof() -> None:
    """Rule #17: cloning without verified owner proof raises PermissionError."""
    policy = VoiceClonePolicy()
    assert policy.is_allowed("user-1", None) is False
    with pytest.raises(PermissionError, match="consent proof"):
        policy.validate_clone_request("user-1", None)

    unverified = VoiceCloneProof(
        owner_user_id="user-1",
        consent_token="tok-123",
        verified=False,
    )
    with pytest.raises(PermissionError):
        policy.validate_clone_request("user-1", unverified)

    wrong_owner = VoiceCloneProof(
        owner_user_id="user-2",
        consent_token="tok-123",
        verified=True,
    )
    with pytest.raises(PermissionError):
        policy.validate_clone_request("user-1", wrong_owner)

    wrong_scope = VoiceCloneProof(
        owner_user_id="user-1",
        consent_token="tok-123",
        verified=True,
        scope="stt_only",
    )
    with pytest.raises(PermissionError):
        policy.validate_clone_request("user-1", wrong_scope)


@pytest.mark.security
def test_voice_clone_allows_verified_matching_owner_proof() -> None:
    """Verified owner proof with voice_clone scope is permitted."""
    policy = VoiceClonePolicy()
    proof = VoiceCloneProof(
        owner_user_id="user-1",
        consent_token="signed-consent-abc",
        verified=True,
        scope="voice_clone",
    )
    assert policy.is_allowed("user-1", proof) is True
    policy.validate_clone_request("user-1", proof)
