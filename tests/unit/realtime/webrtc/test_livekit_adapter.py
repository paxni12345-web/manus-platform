"""Unit tests for LiveKitAdapter short-lived tokens."""

from __future__ import annotations

import pytest

from packages.realtime.webrtc.livekit_adapter import LiveKitAdapter, LiveKitConfig


def test_livekit_short_lived_token() -> None:
    adapter = LiveKitAdapter(
        LiveKitConfig(default_ttl_seconds=300, max_ttl_seconds=900)
    )
    room = adapter.ensure_room("task-room-1")
    token = adapter.create_token(room_name=room, identity="user-1")
    claims = adapter.decode_token_claims(token)
    assert claims["sub"] == "user-1"
    exp = claims["exp"]
    iat = claims["iat"]
    assert isinstance(exp, int) and isinstance(iat, int)
    assert exp - iat == 300

    with pytest.raises(ValueError):
        adapter.create_token(room_name=room, identity="user-1", ttl_seconds=3600)
