"""Data lineage tracking: trajectory -> dataset -> model for deletion propagation."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class LineageRecord:
    """Impact summary when a trajectory is deleted."""

    trajectory_id: str
    affected_datasets: tuple[str, ...]
    affected_models: tuple[str, ...]


@dataclass(slots=True)
class LineageGraph:
    """Tracks trajectory -> dataset -> model lineage."""

    _traj_to_datasets: dict[str, set[str]] = field(default_factory=dict)
    _dataset_to_trajs: dict[str, set[str]] = field(default_factory=dict)
    _dataset_to_models: dict[str, set[str]] = field(default_factory=dict)

    def record_dataset_build(
        self, dataset_id: str, trajectory_ids: tuple[str, ...]
    ) -> None:
        """Link a dataset version to its source trajectory IDs."""
        traj_set = self._dataset_to_trajs.setdefault(dataset_id, set())
        for tid in trajectory_ids:
            traj_set.add(tid)
            self._traj_to_datasets.setdefault(tid, set()).add(dataset_id)

    def record_model_training(self, model_id: str, dataset_id: str) -> None:
        """Link a trained model to the dataset version it consumed."""
        self._dataset_to_models.setdefault(dataset_id, set()).add(model_id)

    def impacted_by_trajectory_deletion(self, trajectory_id: str) -> LineageRecord:
        """Return all datasets and models that include the given trajectory."""
        datasets = sorted(self._traj_to_datasets.get(trajectory_id, set()))
        models: set[str] = set()
        for ds_id in datasets:
            models.update(self._dataset_to_models.get(ds_id, set()))
        return LineageRecord(
            trajectory_id=trajectory_id,
            affected_datasets=tuple(datasets),
            affected_models=tuple(sorted(models)),
        )

    def remove_trajectory(self, trajectory_id: str) -> LineageRecord:
        """Remove a trajectory from lineage and return datasets needing rebuild."""
        record = self.impacted_by_trajectory_deletion(trajectory_id)
        for ds_id in record.affected_datasets:
            self._dataset_to_trajs.get(ds_id, set()).discard(trajectory_id)
        self._traj_to_datasets.pop(trajectory_id, None)
        return record
