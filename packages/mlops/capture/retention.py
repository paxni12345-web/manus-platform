"""Retention policy expiration and PDPA deletion propagation."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from packages.contracts.common import utc_now
from packages.mlops.capture.lineage import LineageGraph, LineageRecord
from packages.mlops.capture.store import TrajectoryStore


@dataclass(frozen=True, slots=True)
class RetentionPolicy:
    """Retention window for captured trajectories."""

    max_age_days: int = 90


@dataclass(slots=True)
class RetentionManager:
    """Expires old trajectories and propagates PDPA deletion requests."""

    store: TrajectoryStore
    lineage: LineageGraph
    policy: RetentionPolicy = field(default_factory=RetentionPolicy)
    _trained_datasets: set[str] = field(default_factory=set)
    _deleted_ids: set[str] = field(default_factory=set)

    def mark_dataset_trained(self, dataset_id: str) -> None:
        """Record that a dataset has already been used for model training."""
        self._trained_datasets.add(dataset_id)

    def delete_for_pdpa(self, trajectory_id: str, *, region: str) -> LineageRecord:
        """Delete a trajectory and return impacted untrained datasets for rebuild."""
        self.store.mark_deleted(trajectory_id, region=region)
        self._deleted_ids.add(trajectory_id)
        record = self.lineage.remove_trajectory(trajectory_id)
        untrained = tuple(
            ds for ds in record.affected_datasets if ds not in self._trained_datasets
        )
        return LineageRecord(
            trajectory_id=trajectory_id,
            affected_datasets=untrained,
            affected_models=record.affected_models,
        )

    def expire_older_than(
        self, trajectory_ids: tuple[str, ...], *, now: datetime | None = None
    ) -> tuple[str, ...]:
        """Expire and delete trajectories older than policy.max_age_days."""
        cutoff = (now or utc_now()) - timedelta(days=self.policy.max_age_days)
        expired: list[str] = []
        for tid in trajectory_ids:
            ref = self.store.get_ref(tid)
            if ref is None or ref.deleted_at is not None:
                continue
            if ref.created_at < cutoff:
                self.delete_for_pdpa(tid, region=ref.region)
                expired.append(tid)
        return tuple(expired)

    def filter_active(self, trajectory_ids: tuple[str, ...]) -> tuple[str, ...]:
        """Exclude deleted trajectory IDs so they never enter a new dataset."""
        return tuple(
            tid
            for tid in trajectory_ids
            if tid not in self._deleted_ids
            and ((ref := self.store.get_ref(tid)) is None or ref.deleted_at is None)
        )
