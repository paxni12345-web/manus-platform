"""Learning package: feedback, trajectory export, prompt registry, A/B, guard."""

from __future__ import annotations

from packages.agent_core.learning.ab_assign import ABAssignment, assign_ab_variant
from packages.agent_core.learning.feedback_ingest import (
    FeedbackIngestor,
    WeeklyFeedbackSummary,
)
from packages.agent_core.learning.prompt_registry import PromptRegistry, PromptVersion
from packages.agent_core.learning.regression_guard import (
    RegressionCheckResult,
    check_eval_regression,
)
from packages.agent_core.learning.trajectory_export import (
    ExportedTrajectory,
    TrajectoryConsentError,
    export_trajectory,
    scrub_pii,
)

__all__ = [
    "ABAssignment",
    "ExportedTrajectory",
    "FeedbackIngestor",
    "PromptRegistry",
    "PromptVersion",
    "RegressionCheckResult",
    "TrajectoryConsentError",
    "WeeklyFeedbackSummary",
    "assign_ab_variant",
    "check_eval_regression",
    "export_trajectory",
    "scrub_pii",
]
