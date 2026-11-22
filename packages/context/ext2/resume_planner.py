"""Resume planner: plans continuation after sleep/crash without repeating work."""

from __future__ import annotations

from pydantic import BaseModel, Field

from packages.context.ext2.world_diff import WorldDiffReport


class ResumeStep(BaseModel):
    """Single planned step in a task's execution plan."""

    step_id: str = Field(min_length=1)
    description: str = Field(min_length=1)
    status: str = Field(default="pending")  # completed | pending | in_progress
    depends_on_keys: list[str] = Field(default_factory=list)


class ResumePlan(BaseModel):
    """Actionable plan for resuming a paused or crashed task."""

    already_completed_ids: list[str] = Field(default_factory=list)
    invalidated_ids: list[str] = Field(default_factory=list)
    next_step_ids: list[str] = Field(default_factory=list)
    world_warnings: list[str] = Field(default_factory=list)


class ResumePlanner:
    """Plans resumption, skipping completed steps unless invalidated by world diff."""

    def plan_resume(
        self,
        steps: list[ResumeStep],
        *,
        world_diff: WorldDiffReport | None = None,
    ) -> ResumePlan:
        """Determine completed, invalidated, and next-to-run step IDs."""
        changed_keys = {c.key for c in world_diff.changes} if world_diff else set()
        already_completed: list[str] = []
        invalidated: list[str] = []
        next_steps: list[str] = []

        for step in steps:
            if step.status == "completed":
                if any(dep in changed_keys for dep in step.depends_on_keys):
                    invalidated.append(step.step_id)
                    next_steps.append(step.step_id)
                else:
                    already_completed.append(step.step_id)
            else:
                next_steps.append(step.step_id)

        warnings = [
            f"[{c.kind}:{c.change_type}] {c.key}"
            for c in (world_diff.changes if world_diff else [])
        ]
        return ResumePlan(
            already_completed_ids=already_completed,
            invalidated_ids=invalidated,
            next_step_ids=next_steps,
            world_warnings=warnings,
        )
