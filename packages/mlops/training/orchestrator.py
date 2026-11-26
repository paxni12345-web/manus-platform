"""Training orchestrator with checkpoint resume and idempotent billing."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from packages.contracts.mlops import TrainingJobSpec
from packages.mlops.training.providers.base import (
    CheckpointArtifact,
    ProviderJobStatus,
    TrainingProvider,
)


@dataclass(slots=True)
class OrchestratedRun:
    """Tracked state for an orchestrated training job across retries/resumes."""

    spec_id: str
    job_ids: list[str] = field(default_factory=list)
    completed_steps: int = 0
    total_billed_usd: Decimal = Decimal("0.00")
    last_checkpoint_uri: str | None = None
    state: str = "pending"
    _billed_steps: set[int] = field(default_factory=set)


class TrainingOrchestrator:
    """Submits, polls, and resumes training jobs without duplicate billing."""

    def __init__(self, provider: TrainingProvider) -> None:
        self._provider = provider
        self._runs: dict[str, OrchestratedRun] = {}

    def start(self, spec: TrainingJobSpec) -> OrchestratedRun:
        """Start a new training run or resume an interrupted one from checkpoint."""
        run = self._runs.get(spec.id)
        if run is None:
            run = OrchestratedRun(spec_id=spec.id)
            self._runs[spec.id] = run

        handle = self._provider.submit(
            spec,
            resume_from_checkpoint=run.last_checkpoint_uri,
            resume_from_step=run.completed_steps,
        )
        run.job_ids.append(handle.job_id)
        run.state = "running"
        return run

    def poll_once(self, spec: TrainingJobSpec) -> ProviderJobStatus:
        """Poll the active provider job and bill only newly completed steps."""
        run = self._runs[spec.id]
        active_job_id = run.job_ids[-1]
        status = self._provider.poll(active_job_id)
        if status.completed_steps > run.completed_steps:
            new_steps = range(run.completed_steps + 1, status.completed_steps + 1)
            unbilled_count = sum(1 for s in new_steps if s not in run._billed_steps)
            if unbilled_count > 0 and status.total_steps > 0:
                per_step_cost = (
                    spec.budget_usd / Decimal(status.total_steps)
                ).quantize(Decimal("0.01"))
                run.total_billed_usd += per_step_cost * unbilled_count
                run._billed_steps.update(new_steps)
            run.completed_steps = status.completed_steps
        if status.checkpoint_uri is not None:
            run.last_checkpoint_uri = status.checkpoint_uri
        run.state = status.state
        return status

    def run_until_terminal(
        self, spec: TrainingJobSpec, *, max_polls: int = 50
    ) -> OrchestratedRun:
        """Start/resume and poll until the job succeeds or fails."""
        run = self.start(spec)
        for _ in range(max_polls):
            status = self.poll_once(spec)
            if status.state in ("succeeded", "failed"):
                break
        return run

    def fetch_latest_checkpoint(self, spec_id: str) -> CheckpointArtifact:
        """Fetch checkpoint artifact for the latest attempt of `spec_id`."""
        run = self._runs[spec_id]
        return self._provider.fetch_checkpoint(run.job_ids[-1])
