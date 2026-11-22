"""Human/agent handoff summary builder preserving goal, state, and files.

Callers: agent_core/long_horizon/__init__.py.
Constraints: Always includes goal, status, completed steps, files, and next actions.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field


@dataclass(slots=True)
class HandoffSummary:
    """Structured context summary for handing off a task to a human or peer."""

    task_id: str
    goal: str
    status: str
    completed_steps: list[str] = field(default_factory=list)
    files: list[str] = field(default_factory=list)
    open_questions: list[str] = field(default_factory=list)
    markdown: str = ""


def build_handoff_summary(
    *,
    task_id: str,
    goal: str,
    status: str,
    completed_steps: Sequence[str] = (),
    files: Sequence[str] = (),
    open_questions: Sequence[str] = (),
) -> HandoffSummary:
    """Construct a structured HandoffSummary with markdown rendering."""
    lines = [
        f"# Task Handoff ({task_id})",
        f"- **Goal**: {goal}",
        f"- **Status**: {status}",
    ]
    if completed_steps:
        lines.append("- **Completed**: " + "; ".join(completed_steps))
    if files:
        lines.append("- **Files**: " + ", ".join(files))
    if open_questions:
        lines.append("- **Open Questions**: " + "; ".join(open_questions))

    return HandoffSummary(
        task_id=task_id,
        goal=goal,
        status=status,
        completed_steps=list(completed_steps),
        files=list(files),
        open_questions=list(open_questions),
        markdown="\n".join(lines),
    )
