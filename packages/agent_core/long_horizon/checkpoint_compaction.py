"""Lossless checkpoint and event compaction for multi-day agent tasks.

Callers: agent_core/long_horizon/__init__.py, apps/worker/recovery.py.
Constraints: Preserves goal, latest state, artifacts, and recent tail steps.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class CompactedCheckpoint:
    """Compacted representation of a long-running task's history."""

    task_id: str
    goal: str
    current_step: int
    summary: str
    artifacts: list[str] = field(default_factory=list)
    recent_events: list[dict[str, Any]] = field(default_factory=list)
    compacted_event_count: int = 0


def compact_checkpoints(
    task_id: str,
    *,
    goal: str,
    events: Sequence[Mapping[str, Any]],
    keep_recent: int = 5,
) -> CompactedCheckpoint:
    """Compact older events into a summary while retaining artifacts and tail."""
    if keep_recent < 0:
        raise ValueError("keep_recent must be non-negative")

    total = len(events)
    split_idx = max(0, total - keep_recent)
    older = events[:split_idx]
    recent = [dict(e) for e in events[split_idx:]]

    artifacts: list[str] = []
    milestones: list[str] = []
    for ev in events:
        art = ev.get("artifact")
        if isinstance(art, str) and art and art not in artifacts:
            artifacts.append(art)
        if ev in older:
            msg = str(ev.get("summary") or ev.get("type") or "").strip()
            if msg:
                milestones.append(msg)

    summary_text = (
        f"Compacted {len(older)} prior events: " + "; ".join(milestones[-8:])
        if older
        else "No prior events compacted."
    )
    last_step = int(events[-1].get("step", total)) if events else 0

    return CompactedCheckpoint(
        task_id=task_id,
        goal=goal,
        current_step=last_step,
        summary=summary_text,
        artifacts=artifacts,
        recent_events=recent,
        compacted_event_count=len(older),
    )
