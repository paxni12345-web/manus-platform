"""Unit tests for StuckDetector."""

from __future__ import annotations

from packages.contracts.gui import GuiActionKind, GuiActionSpec
from packages.gui_agent.planner.stuck_detector import StuckDetector, StuckReason


def test_detects_stuck_within_5_steps_and_suggests_replan_or_takeover() -> None:
    detector = StuckDetector(
        window_size=5, unchanged_threshold=3, ping_pong_threshold=4
    )
    click = GuiActionSpec(kind=GuiActionKind.click, x=100, y=100)

    assert detector.record("hash-A", click).stuck is False
    assert detector.record("hash-A", click).stuck is False
    res_loop = detector.record("hash-A", click)
    assert res_loop.stuck is True
    assert res_loop.reason == StuckReason.action_loop
    assert res_loop.recommended_strategy == "replan"

    detector.reset()
    assert detector.record("hash-A", click).stuck is False
    assert detector.record("hash-B", click).stuck is False
    assert detector.record("hash-A", click).stuck is False
    res_ping_pong = detector.record("hash-B", click)
    assert res_ping_pong.stuck is True
    assert res_ping_pong.reason == StuckReason.ping_pong
    assert res_ping_pong.recommended_strategy == "takeover"
