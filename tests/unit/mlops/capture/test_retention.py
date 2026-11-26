"""Unit tests for RetentionManager PDPA deletion and expiration."""

from __future__ import annotations

from datetime import timedelta

from packages.contracts.common import utc_now
from packages.contracts.mlops import ConsentScope
from packages.mlops.capture.lineage import LineageGraph
from packages.mlops.capture.retention import RetentionManager, RetentionPolicy
from packages.mlops.capture.schema import Trajectory, TrajectoryOutcome
from packages.mlops.capture.store import TrajectoryStore


def test_pdpa_deletion_excludes_trajectory_from_new_datasets() -> None:
    store = TrajectoryStore()
    lineage = LineageGraph()
    mgr = RetentionManager(store=store, lineage=lineage)

    t1 = Trajectory(
        task_id="task-1",
        owner_hash="d" * 32,
        region="ap-southeast-1",
        outcome=TrajectoryOutcome.success,
        consent_scope=ConsentScope.training_redacted,
    )
    t2 = Trajectory(
        task_id="task-2",
        owner_hash="e" * 32,
        region="ap-southeast-1",
        outcome=TrajectoryOutcome.success,
        consent_scope=ConsentScope.training_redacted,
    )
    store.save(t1)
    store.save(t2)
    lineage.record_dataset_build("ds-untrained", (t1.id, t2.id))
    lineage.record_dataset_build("ds-trained", (t1.id,))
    mgr.mark_dataset_trained("ds-trained")

    impact = mgr.delete_for_pdpa(t1.id, region="ap-southeast-1")
    assert impact.affected_datasets == ("ds-untrained",)
    assert mgr.filter_active((t1.id, t2.id)) == (t2.id,)


def test_retention_expiration_removes_old_trajectories() -> None:
    store = TrajectoryStore()
    lineage = LineageGraph()
    mgr = RetentionManager(
        store=store, lineage=lineage, policy=RetentionPolicy(max_age_days=30)
    )
    old_t = Trajectory(
        task_id="task-old",
        owner_hash="f" * 32,
        region="ap-southeast-1",
        outcome=TrajectoryOutcome.success,
        consent_scope=ConsentScope.training_redacted,
    )
    store.save(old_t)
    future_now = utc_now() + timedelta(days=45)
    expired = mgr.expire_older_than((old_t.id,), now=future_now)
    assert expired == (old_t.id,)
    assert mgr.filter_active((old_t.id,)) == ()
