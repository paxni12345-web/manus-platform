"""Tests for ResumePlanner."""

from __future__ import annotations

from packages.context.ext2.resume_planner import ResumePlanner, ResumeStep
from packages.context.ext2.world_diff import WorldChange, WorldDiffReport


def test_resume_planner_skips_completed_and_requeues_invalidated() -> None:
    """Completed steps are not repeated unless a dependency changed."""
    steps = [
        ResumeStep(
            step_id="s1",
            description="Fetch schema",
            status="completed",
            depends_on_keys=["schema.sql"],
        ),
        ResumeStep(
            step_id="s2",
            description="Build report",
            status="completed",
            depends_on_keys=["data.csv"],
        ),
        ResumeStep(step_id="s3", description="Publish", status="pending"),
    ]
    diff = WorldDiffReport(
        checkpoint_id="c1",
        resume_id="r1",
        changes=[
            WorldChange(
                kind="file",
                key="data.csv",
                change_type="modified",
                detail="updated",
            )
        ],
    )
    plan = ResumePlanner().plan_resume(steps, world_diff=diff)
    assert plan.already_completed_ids == ["s1"]
    assert plan.invalidated_ids == ["s2"]
    assert plan.next_step_ids == ["s2", "s3"]
