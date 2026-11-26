"""Unit tests for deterministic, sticky A/B user assignment."""

from __future__ import annotations

from packages.mlops.registry.ab_assignment import ABAssigner, ExperimentArm


def test_same_user_always_maps_to_same_arm() -> None:
    assigner = ABAssigner(
        experiment_id="exp-2026-rollout",
        arms=(ExperimentArm("control", 50), ExperimentArm("treatment", 50)),
    )

    for uid in ("user-101", "user-202", "user-303", "user-404"):
        first = assigner.assign(uid)
        second = assigner.assign(uid)
        assert first == second


def test_assignment_distribution_is_balanced() -> None:
    assigner = ABAssigner(
        experiment_id="exp-balance",
        arms=(ExperimentArm("control", 50), ExperimentArm("treatment", 50)),
    )
    counts = {"control": 0, "treatment": 0}
    for i in range(1000):
        res = assigner.assign(f"u-{i}")
        counts[res.arm] += 1

    assert 420 <= counts["control"] <= 580
    assert 420 <= counts["treatment"] <= 580
