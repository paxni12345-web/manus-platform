"""Tests for HandoffBuilder and HandoffPacket."""

from __future__ import annotations

from packages.context.ext2.handoff import HandoffBuilder


def test_handoff_packet_contains_complete_context_for_receiver() -> None:
    """Receiver has goal, constraints, completed work, next actions, and artifacts."""
    packet = HandoffBuilder().build(
        from_agent="planner",
        to_agent="executor",
        goal="Deploy canary build",
        constraints=["Zero downtime", "Max error rate 0.1%"],
        completed_work=["Built wheel", "Verified unit tests"],
        next_actions=["Run smoke test on canary"],
        artifacts=["dist/app-0.1.0.whl"],
        open_risks=["Cache warm-up latency"],
    )
    rendered = packet.render()
    assert "planner -> executor" in rendered
    assert "Zero downtime" in rendered
    assert "Run smoke test on canary" in rendered
    assert "dist/app-0.1.0.whl" in rendered
