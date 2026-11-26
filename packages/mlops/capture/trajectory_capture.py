"""Event-stream trajectory capturer with zero-row guarantee for unconsented tasks."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Protocol

from packages.contracts.mlops import ConsentScope
from packages.mlops.capture.consent_filter import ConsentFilter, OrgPolicy
from packages.mlops.capture.redaction import TrajectoryRedactor
from packages.mlops.capture.schema import Step, Trajectory, TrajectoryOutcome


class ContentBlobWriter(Protocol):
    """Port for writing redacted step content to object storage."""

    def put_text(self, *, region: str, key: str, text: str) -> str: ...


class InMemoryBlobWriter:
    """Pure-Python in-memory blob writer for unit tests and local capture."""

    def __init__(self) -> None:
        self.blobs: dict[str, str] = {}

    def put_text(self, *, region: str, key: str, text: str) -> str:
        uri = f"obj://{region}/{key}"
        self.blobs[uri] = text
        return uri


@dataclass(frozen=True, slots=True)
class CaptureEvent:
    """Single event from a completed task's execution stream."""

    role: str
    content: str
    tool_calls: tuple[str, ...] = ()
    observation: str | None = None
    cost: Decimal = Decimal("0")


@dataclass(slots=True)
class TrajectoryCapturer:
    """Captures completed tasks into redacted trajectories when consent permits."""

    consent_filter: ConsentFilter = field(default_factory=ConsentFilter)
    redactor: TrajectoryRedactor = field(default_factory=TrajectoryRedactor)
    blob_writer: ContentBlobWriter = field(default_factory=InMemoryBlobWriter)

    def capture_completed_task(
        self,
        *,
        task_id: str,
        owner_id: str,
        region: str,
        user_scope: ConsentScope,
        org_policy: OrgPolicy,
        events: tuple[CaptureEvent, ...],
        outcome: TrajectoryOutcome,
        categories: tuple[str, ...] = (),
        labels: dict[str, str] | None = None,
    ) -> Trajectory | None:
        """Build a Trajectory only if consent and policy checks pass; else None."""
        decision = self.consent_filter.evaluate(
            user_scope=user_scope,
            org_policy=org_policy,
            categories=categories,
            for_training=True,
        )
        if not decision.allowed:
            return None

        owner_hash = hashlib.sha256(owner_id.encode("utf-8")).hexdigest()[:32]
        steps: list[Step] = []
        for idx, event in enumerate(events):
            redacted_content = self.redactor.redact_text(event.content).text
            content_ref = self.blob_writer.put_text(
                region=region,
                key=f"trajectories/{task_id}/step_{idx}_content.txt",
                text=redacted_content,
            )
            obs_ref: str | None = None
            if event.observation is not None:
                redacted_obs = self.redactor.redact_text(event.observation).text
                obs_ref = self.blob_writer.put_text(
                    region=region,
                    key=f"trajectories/{task_id}/step_{idx}_obs.txt",
                    text=redacted_obs,
                )
            steps.append(
                Step(
                    role=event.role,
                    content_ref=content_ref,
                    tool_calls=event.tool_calls,
                    observations_ref=obs_ref,
                    cost=event.cost,
                )
            )

        return Trajectory(
            task_id=task_id,
            owner_hash=owner_hash,
            region=region,
            steps=tuple(steps),
            outcome=outcome,
            labels=dict(labels or {}),
            consent_scope=decision.effective_scope,
        )
