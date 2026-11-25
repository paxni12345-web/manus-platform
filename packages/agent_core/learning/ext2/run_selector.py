"""Eligible run selector for the offline learning pipeline.

Callers: learning_worker.
Constraints: Only verifier-passed completed runs without DLP/legal-hold; <= 300 LOC.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from packages.agent_core.learning.ext2.consent import ConsentManager


class RunCandidate(BaseModel):
    """Metadata summary of a completed task run evaluated for learning."""

    model_config = ConfigDict(extra="forbid")

    task_id: str = Field(min_length=1, max_length=64)
    owner_id: str = Field(min_length=2, max_length=64)
    status: str
    verifier_passed: bool = False
    dlp_flagged: bool = False
    legal_hold: bool = False
    steps_count: int = Field(default=0, ge=0)


def is_run_eligible(run: RunCandidate, consent: ConsentManager | None = None) -> bool:
    """Return True iff run is completed, verifier-passed, unflagged, and consented."""
    if run.status != "completed":
        return False
    if not run.verifier_passed:
        return False
    if run.dlp_flagged or run.legal_hold:
        return False
    if consent is not None and not consent.is_trace_allowed(run.owner_id):
        return False
    return True


def select_eligible_runs(
    runs: list[RunCandidate], consent: ConsentManager | None = None
) -> list[RunCandidate]:
    """Filter `runs` to those eligible for learning distillation."""
    return [run for run in runs if is_run_eligible(run, consent=consent)]


__all__ = ["RunCandidate", "is_run_eligible", "select_eligible_runs"]
