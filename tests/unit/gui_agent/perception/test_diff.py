"""Unit tests for `packages.gui_agent.perception.diff`."""

from __future__ import annotations

from packages.gui_agent.perception.diff import compute_screen_diff


def test_diff_flags_unchanged_screen_as_ineffective() -> None:
    frame = b"screen-bytes-123456"
    same = compute_screen_diff(frame, frame)
    assert same.changed is False
    assert same.action_effective is False

    changed = compute_screen_diff(frame, b"screen-bytes-999999")
    assert changed.changed is True
    assert changed.action_effective is True
