"""Abstract execution traces into PII-free canonical step sequences.

Callers: skill_distiller, macro_miner, learning_worker.
Constraints: All outputs scrubbed via privacy_scrub; <= 300 LOC.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from packages.agent_core.learning.ext2.privacy_scrub import scrub_text


class AbstractStep(BaseModel):
    """Sanitized, domain-abstracted step in an execution trace."""

    model_config = ConfigDict(extra="forbid")

    index: int = Field(ge=0)
    action: str = Field(min_length=1, max_length=128)
    tool: str = Field(default="unknown", max_length=64)
    outcome: str = Field(default="ok", max_length=32)
    note: str = Field(default="", max_length=300)


class AbstractTrace(BaseModel):
    """PII-free sequence of steps representing a task execution."""

    model_config = ConfigDict(extra="forbid")

    task_id: str = Field(min_length=1, max_length=64)
    goal_summary: str = Field(min_length=1, max_length=300)
    steps: list[AbstractStep] = Field(default_factory=list)


def abstract_trace(trace: dict[str, Any]) -> AbstractTrace:
    """Convert a raw trace dictionary into an AbstractTrace with PII stripped."""
    task_id = str(trace.get("task_id", "unknown"))[:64]
    raw_goal = str(trace.get("goal", "completed task"))
    goal_summary = scrub_text(raw_goal)[:300] or "completed task"

    raw_steps = trace.get("steps", [])
    steps: list[AbstractStep] = []
    if isinstance(raw_steps, list):
        for idx, item in enumerate(raw_steps):
            if not isinstance(item, dict):
                continue
            action = scrub_text(str(item.get("action", "step")))[:128] or "step"
            tool = scrub_text(str(item.get("tool", "unknown")))[:64] or "unknown"
            outcome = str(item.get("outcome", "ok"))[:32] or "ok"
            note = scrub_text(str(item.get("note", "")))[:300]
            steps.append(
                AbstractStep(
                    index=idx,
                    action=action,
                    tool=tool,
                    outcome=outcome,
                    note=note,
                )
            )

    return AbstractTrace(
        task_id=task_id,
        goal_summary=goal_summary,
        steps=steps,
    )


__all__ = ["AbstractStep", "AbstractTrace", "abstract_trace"]
