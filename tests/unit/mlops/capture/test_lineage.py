"""Unit tests for LineageGraph deletion impact tracking."""

from __future__ import annotations

from packages.mlops.capture.lineage import LineageGraph


def test_deleting_trajectory_identifies_datasets_to_rebuild() -> None:
    graph = LineageGraph()
    graph.record_dataset_build("ds-v1", ("t1", "t2"))
    graph.record_dataset_build("ds-v2", ("t2", "t3"))
    graph.record_model_training("model-alpha", "ds-v1")

    impact = graph.remove_trajectory("t2")
    assert impact.affected_datasets == ("ds-v1", "ds-v2")
    assert impact.affected_models == ("model-alpha",)
    assert graph.impacted_by_trajectory_deletion("t2").affected_datasets == ()
