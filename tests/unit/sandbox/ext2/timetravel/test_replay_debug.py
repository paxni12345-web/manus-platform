"""Tests for cassette-based replay debugging."""

from __future__ import annotations

from packages.sandbox.ext2.timetravel.replay_debug import CassetteEntry, replay_range


def test_replay_reproduces_failure_at_exact_same_step() -> None:
    cassette = [
        CassetteEntry(
            step_seq=1,
            tool_name="file_write",
            args={"path": "a.py"},
            recorded_output="ok",
        ),
        CassetteEntry(
            step_seq=2,
            tool_name="shell",
            args={"cmd": "pytest"},
            recorded_output=None,
            recorded_error="AssertionError at line 14",
        ),
        CassetteEntry(
            step_seq=3,
            tool_name="file_read",
            args={"path": "a.py"},
            recorded_output="x",
        ),
    ]

    r1 = replay_range(cassette, start_step=1, end_step=3)
    r2 = replay_range(cassette, start_step=1, end_step=3)

    assert not r1.succeeded
    assert r1.failure is not None
    assert r1.failure.step_seq == 2
    assert r1.failure == r2.failure
    assert r1.replayed_steps == (1, 2)
