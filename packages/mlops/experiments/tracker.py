"""Experiment run tracker for parameters, metrics, artifacts, datasets, and seeds."""

from __future__ import annotations

from typing import Any

from packages.contracts.mlops import ExperimentRun


class ExperimentTracker:
    """In-memory tracker for reproducible ExperimentRun records."""

    def __init__(self) -> None:
        self._runs: dict[str, ExperimentRun] = {}

    def start_run(
        self,
        *,
        name: str,
        seed: int,
        commit_sha: str,
        params: dict[str, Any] | None = None,
        dataset_version: str | None = None,
    ) -> ExperimentRun:
        merged_params = dict(params or {})
        if dataset_version is not None:
            merged_params["dataset_version"] = dataset_version
        run = ExperimentRun(
            name=name,
            params=merged_params,
            seed=seed,
            commit_sha=commit_sha,
        )
        self._runs[run.id] = run
        return run

    def log_metrics(self, run_id: str, metrics: dict[str, float]) -> ExperimentRun:
        run = self.get_run(run_id)
        updated_metrics = dict(run.metrics)
        updated_metrics.update(metrics)
        updated = run.model_copy(update={"metrics": updated_metrics})
        self._runs[run_id] = updated
        return updated

    def log_artifact(self, run_id: str, artifact_uri: str) -> ExperimentRun:
        run = self.get_run(run_id)
        updated = run.model_copy(update={"artifacts": (*run.artifacts, artifact_uri)})
        self._runs[run_id] = updated
        return updated

    def get_run(self, run_id: str) -> ExperimentRun:
        if run_id not in self._runs:
            raise KeyError(f"ExperimentRun {run_id!r} not found")
        return self._runs[run_id]

    def list_runs(self, name: str | None = None) -> list[ExperimentRun]:
        runs = list(self._runs.values())
        if name is not None:
            runs = [r for r in runs if r.name == name]
        return runs
