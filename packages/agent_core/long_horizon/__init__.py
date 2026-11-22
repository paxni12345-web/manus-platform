"""Long-horizon package: wake scheduling, compaction, handoff, resume gate."""

from __future__ import annotations

from packages.agent_core.long_horizon.checkpoint_compaction import (
    CompactedCheckpoint,
    compact_checkpoints,
)
from packages.agent_core.long_horizon.handoff import (
    HandoffSummary,
    build_handoff_summary,
)
from packages.agent_core.long_horizon.resume_policy import (
    ResumeDecision,
    ResumePolicyResult,
    evaluate_resume_policy,
)
from packages.agent_core.long_horizon.wake_scheduler import (
    SleepRecord,
    WakeScheduler,
)

__all__ = [
    "CompactedCheckpoint",
    "HandoffSummary",
    "ResumeDecision",
    "ResumePolicyResult",
    "SleepRecord",
    "WakeScheduler",
    "build_handoff_summary",
    "compact_checkpoints",
    "evaluate_resume_policy",
]
