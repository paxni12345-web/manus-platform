"""Unit tests for VideoDubbingService voice-cloning consent enforcement."""

from __future__ import annotations

import pytest

from packages.realtime.video.dubbing import DubbingRequest, VideoDubbingService
from packages.realtime.voice.clone_policy import VoiceCloneProof


def test_dubbing_blocks_voice_cloning_without_owner_consent() -> None:
    svc = VideoDubbingService()
    with pytest.raises(PermissionError):
        svc.dub(
            DubbingRequest(
                source_text="สวัสดี",
                target_lang="en",
                clone_owner_user_id="celeb-1",
                clone_proof=None,
            )
        )

    # Standard synthetic voice works without cloning proof
    synthetic = svc.dub(DubbingRequest(source_text="สวัสดี", target_lang="en"))
    assert synthetic.cloned is False

    # Verified owner proof allows cloning
    cloned = svc.dub(
        DubbingRequest(
            source_text="สวัสดี",
            target_lang="en",
            clone_owner_user_id="user-1",
            clone_proof=VoiceCloneProof(
                owner_user_id="user-1", consent_token="tok-ok", verified=True
            ),
        )
    )
    assert cloned.cloned is True
