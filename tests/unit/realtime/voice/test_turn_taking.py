"""Unit tests for TurnTakingPolicy."""

from __future__ import annotations

from packages.realtime.voice.turn_taking import TurnTakingPolicy


def test_turn_taking_never_interrupts_active_speaker() -> None:
    policy = TurnTakingPolicy(min_confidence=0.5)
    assert (
        policy.decide(
            is_user_speaking=True,
            endpoint_reached=True,
            transcript="สวัสดี",
            confidence=0.95,
        ).action
        == "wait"
    )
    assert (
        policy.decide(
            is_user_speaking=False,
            endpoint_reached=False,
            transcript="สวัสดี",
            confidence=0.95,
        ).action
        == "wait"
    )
    assert (
        policy.decide(
            is_user_speaking=False,
            endpoint_reached=True,
            transcript="...",
            confidence=0.3,
        ).action
        == "clarify"
    )
    assert (
        policy.decide(
            is_user_speaking=False,
            endpoint_reached=True,
            transcript="สวัสดีครับ",
            confidence=0.9,
        ).action
        == "respond"
    )
