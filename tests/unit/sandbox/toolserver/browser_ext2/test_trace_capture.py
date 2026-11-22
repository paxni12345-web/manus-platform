"""Unit tests for browser_ext2.trace_capture."""

from __future__ import annotations

from packages.sandbox.toolserver.browser_ext2.trace_capture import TraceRecorder


def test_trace_roundtrip_and_full_replay() -> None:
    rec = TraceRecorder("trace-001")
    html_1 = "<html><body><h1>Step 1</h1></body></html>"
    html_2 = "<html><body><h1>Step 2</h1></body></html>"
    rec.record(action="navigate", target="https://app.local/1", html=html_1)
    rec.record(action="click", target="#next", html=html_2)

    raw_json = rec.to_json()
    restored = TraceRecorder.from_json(raw_json)
    assert len(restored.steps) == 2

    pages = {0: html_1, 1: html_2}
    report = restored.replay(lambda step: pages[step.step_index])
    assert report.matched is True
    assert report.total_steps == 2
    assert report.replayed_steps == 2
