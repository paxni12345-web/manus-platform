"""Unit tests for region-isolated TrajectoryStore."""

from __future__ import annotations

import pytest

from packages.contracts.mlops import ConsentScope
from packages.mlops.capture.schema import Step, Trajectory, TrajectoryOutcome
from packages.mlops.capture.store import RegionIsolationError, TrajectoryStore


def test_store_round_trip_and_cross_region_blocked() -> None:
    store = TrajectoryStore()
    traj = Trajectory(
        task_id="task-sg-1",
        owner_hash="c" * 32,
        region="ap-southeast-1",
        steps=(Step(role="user", content_ref="obj://ap-southeast-1/k.txt"),),
        outcome=TrajectoryOutcome.success,
        consent_scope=ConsentScope.training_redacted,
    )
    ref = store.save(traj)
    assert ref.region == "ap-southeast-1"

    loaded = store.load(traj.id, region="ap-southeast-1")
    assert loaded == traj

    with pytest.raises(RegionIsolationError):
        store.load(traj.id, region="eu-west-1")
