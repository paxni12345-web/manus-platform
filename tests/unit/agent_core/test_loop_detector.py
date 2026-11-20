"""Unit tests for packages/agent_core/loop_detector.py.

Covers: Detecting identical tool+args repeats (>=3), detecting alternating A-B-A-B
patterns, escalating from replan to ask_user, and zero false positives on normal work.
"""

from __future__ import annotations

from packages.agent_core.loop_detector import (
    LoopDetector,
    LoopPattern,
    LoopResolutionAction,
)


def test_detects_identical_tool_and_args_repeat_three_times() -> None:
    """Calling the same tool with identical arguments 3 times triggers replan."""
    detector = LoopDetector()

    r1 = detector.record("file_read", {"path": "notes.md"})
    r2 = detector.record("file_read", {"path": "notes.md"})
    assert r1.detected is False
    assert r2.detected is False

    r3 = detector.record("file_read", {"path": "notes.md"})
    assert r3.detected is True
    assert r3.pattern == LoopPattern.identical_repeat
    assert r3.repeat_count == 3
    assert r3.action == LoopResolutionAction.replan
    assert r3.involved_tools == ("file_read",)


def test_detects_alternating_abab_pattern_and_escalates() -> None:
    """Alternating A-B-A-B calls with identical args trigger detection and escalate."""
    detector = LoopDetector()

    assert detector.record("browser_click", {"index": 2}).detected is False
    assert detector.record("browser_view", {}).detected is False
    assert detector.record("browser_click", {"index": 2}).detected is False

    r4 = detector.record("browser_view", {})
    assert r4.detected is True
    assert r4.pattern == LoopPattern.alternating_abab
    assert r4.action == LoopResolutionAction.replan
    assert r4.involved_tools == ("browser_click", "browser_view")

    # A subsequent loop in the same session escalates to ask_user
    detector.record("shell_exec", {"command": "pytest"})
    detector.record("shell_exec", {"command": "pytest"})
    r_escalated = detector.record("shell_exec", {"command": "pytest"})
    assert r_escalated.detected is True
    assert r_escalated.action == LoopResolutionAction.ask_user


def test_normal_work_with_varying_args_does_not_false_positive() -> None:
    """Calling the same tool or alternating tools with different args is not a loop."""
    detector = LoopDetector()

    for idx in range(6):
        res = detector.record("file_read", {"path": f"src/module_{idx}.py"})
        assert res.detected is False

    # Alternating search -> fetch across distinct queries/URLs is normal workflow
    normal_sequence = [
        ("web_search", {"query": "Thailand GDP 2025"}),
        ("web_fetch", {"url": "https://example.com/gdp-2025"}),
        ("web_search", {"query": "Thailand inflation 2026"}),
        ("web_fetch", {"url": "https://example.com/inflation-2026"}),
    ]
    check = detector.check_steps(normal_sequence)
    assert check.detected is False
    assert check.pattern == LoopPattern.none
