"""Base TrainingProvider protocol and offline adapter implementation."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Protocol
from uuid import uuid4

from packages.contracts.mlops import TrainingJobSpec


@dataclass(frozen=True, slots=True)
class ProviderJobHandle:
    """Handle returned when submitting a training job to a provider."""

    job_id: str
    provider: str
    checkpoint_uri: str | None = None


@dataclass(frozen=True, slots=True)
class ProviderJobStatus:
    """Current status, progress, and cumulative billed amount for a job."""

    job_id: str
    state: str  # "queued" | "running" | "succeeded" | "failed"
    completed_steps: int
    total_steps: int
    billed_usd: Decimal
    checkpoint_uri: str | None = None
    error: str | None = None


@dataclass(frozen=True, slots=True)
class CheckpointArtifact:
    """Metadata for a trained checkpoint artifact produced by a provider."""

    checkpoint_id: str
    job_id: str
    artifact_uri: str
    completed_steps: int
    metrics: dict[str, float] = field(default_factory=dict)


class TrainingProvider(Protocol):
    """Protocol implemented by all remote and local training providers."""

    name: str

    def submit(
        self,
        spec: TrainingJobSpec,
        *,
        resume_from_checkpoint: str | None = None,
        resume_from_step: int = 0,
    ) -> ProviderJobHandle:
        """Submit a training job, optionally resuming from an existing checkpoint."""
        ...

    def poll(self, job_id: str) -> ProviderJobStatus:
        """Poll current job status and cumulative billed cost."""
        ...

    def fetch_checkpoint(self, job_id: str) -> CheckpointArtifact:
        """Retrieve the latest checkpoint artifact for `job_id`."""
        ...


@dataclass(slots=True)
class _OfflineJobRecord:
    spec: TrainingJobSpec
    total_steps: int
    completed_steps: int
    state: str
    billed_usd: Decimal
    checkpoint_uri: str
    fail_at_step: int | None = None


class OfflineProviderAdapter:
    """Pure-Python offline training provider adapter with deterministic state."""

    name: str = "offline"

    def __init__(
        self,
        *,
        total_steps: int = 4,
        fail_first_attempt_at_step: int | None = None,
    ) -> None:
        self._total_steps = total_steps
        self._fail_at_step = fail_first_attempt_at_step
        self._jobs: dict[str, _OfflineJobRecord] = {}
        self._attempts = 0

    def submit(
        self,
        spec: TrainingJobSpec,
        *,
        resume_from_checkpoint: str | None = None,
        resume_from_step: int = 0,
    ) -> ProviderJobHandle:
        """Submit or resume a deterministic offline training job."""
        self._attempts += 1
        job_id = f"{self.name}_{uuid4().hex[:10]}"
        ckpt_uri = (
            resume_from_checkpoint
            or f"ckpt://{self.name}/{job_id}/step_{resume_from_step}"
        )
        fail_step = self._fail_at_step if self._attempts == 1 else None
        self._jobs[job_id] = _OfflineJobRecord(
            spec=spec,
            total_steps=self._total_steps,
            completed_steps=resume_from_step,
            state="running",
            billed_usd=Decimal("0.00"),
            checkpoint_uri=ckpt_uri,
            fail_at_step=fail_step,
        )
        return ProviderJobHandle(
            job_id=job_id,
            provider=self.name,
            checkpoint_uri=ckpt_uri,
        )

    def poll(self, job_id: str) -> ProviderJobStatus:
        """Advance one step deterministically and return updated status."""
        rec = self._jobs[job_id]
        if rec.state in ("succeeded", "failed"):
            return ProviderJobStatus(
                job_id=job_id,
                state=rec.state,
                completed_steps=rec.completed_steps,
                total_steps=rec.total_steps,
                billed_usd=rec.billed_usd,
                checkpoint_uri=rec.checkpoint_uri,
                error="simulated mid-run failure" if rec.state == "failed" else None,
            )
        next_step = min(rec.total_steps, rec.completed_steps + 1)
        step_cost = (rec.spec.budget_usd / Decimal(rec.total_steps)).quantize(
            Decimal("0.01")
        )
        rec.completed_steps = next_step
        rec.billed_usd += step_cost
        rec.checkpoint_uri = f"ckpt://{self.name}/{job_id}/step_{next_step}"
        if rec.fail_at_step is not None and next_step >= rec.fail_at_step:
            rec.state = "failed"
            return ProviderJobStatus(
                job_id=job_id,
                state="failed",
                completed_steps=rec.completed_steps,
                total_steps=rec.total_steps,
                billed_usd=rec.billed_usd,
                checkpoint_uri=rec.checkpoint_uri,
                error="simulated mid-run failure",
            )
        if next_step >= rec.total_steps:
            rec.state = "succeeded"
        return ProviderJobStatus(
            job_id=job_id,
            state=rec.state,
            completed_steps=rec.completed_steps,
            total_steps=rec.total_steps,
            billed_usd=rec.billed_usd,
            checkpoint_uri=rec.checkpoint_uri,
        )

    def fetch_checkpoint(self, job_id: str) -> CheckpointArtifact:
        """Return the latest checkpoint artifact for `job_id`."""
        rec = self._jobs[job_id]
        return CheckpointArtifact(
            checkpoint_id=f"ckpt_{job_id}_{rec.completed_steps}",
            job_id=job_id,
            artifact_uri=rec.checkpoint_uri,
            completed_steps=rec.completed_steps,
            metrics={"loss": round(1.0 / (rec.completed_steps + 1), 4)},
        )
