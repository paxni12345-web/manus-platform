"""Checkpoint registry with full dataset, hparams, and parent lineage tracking."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any


@dataclass(frozen=True, slots=True)
class CheckpointRecord:
    """Immutable provenance record for a saved model checkpoint."""

    checkpoint_id: str
    job_id: str
    base_model: str
    dataset_version: str
    method: str
    hparams: dict[str, Any]
    artifact_uri: str
    metrics: dict[str, float] = field(default_factory=dict)
    parent_checkpoint_id: str | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


class CheckpointRegistry:
    """In-memory checkpoint registry supporting full lineage traceability."""

    def __init__(self) -> None:
        self._records: dict[str, CheckpointRecord] = {}

    def register(self, record: CheckpointRecord) -> None:
        """Register a checkpoint; validates parent existence if specified."""
        if record.checkpoint_id in self._records:
            raise ValueError(f"Checkpoint {record.checkpoint_id!r} already exists")
        if (
            record.parent_checkpoint_id is not None
            and record.parent_checkpoint_id not in self._records
        ):
            raise KeyError(
                f"Parent checkpoint {record.parent_checkpoint_id!r} not found"
            )
        self._records[record.checkpoint_id] = record

    def get(self, checkpoint_id: str) -> CheckpointRecord:
        """Fetch a checkpoint record by ID."""
        if checkpoint_id not in self._records:
            raise KeyError(f"Checkpoint {checkpoint_id!r} not found")
        return self._records[checkpoint_id]

    def lineage(self, checkpoint_id: str) -> tuple[CheckpointRecord, ...]:
        """Return full ancestry from root checkpoint down to `checkpoint_id`."""
        chain: list[CheckpointRecord] = []
        current_id: str | None = checkpoint_id
        while current_id is not None:
            rec = self.get(current_id)
            chain.append(rec)
            current_id = rec.parent_checkpoint_id
        chain.reverse()
        return tuple(chain)
