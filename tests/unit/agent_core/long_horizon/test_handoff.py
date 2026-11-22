"""Unit tests for packages/agent_core/long_horizon/handoff.py."""

from __future__ import annotations

from packages.agent_core.long_horizon.handoff import build_handoff_summary


def test_handoff_summary_includes_goal_status_and_files() -> None:
    summary = build_handoff_summary(
        task_id="task-7",
        goal="Deploy landing page",
        status="waiting_user",
        completed_steps=["Built HTML", "Verified CSS"],
        files=["dist/index.html"],
        open_questions=["Confirm custom domain?"],
    )
    assert summary.goal == "Deploy landing page"
    assert summary.status == "waiting_user"
    assert "dist/index.html" in summary.files
    assert "Deploy landing page" in summary.markdown
    assert "dist/index.html" in summary.markdown
