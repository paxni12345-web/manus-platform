"""Unit tests for trajectory capture schema."""

from __future__ import annotations

import json
from decimal import Decimal

import pytest
from pydantic import ValidationError

from packages.contracts.mlops import ConsentScope
from packages.mlops.capture.schema import Step, Trajectory, TrajectoryOutcome


def test_trajectory_round_trip_and_compact_size() -> None:
    step = Step(
        role="assistant",
        content_ref="obj://ap-southeast-1/traj/1/step0.txt",
        tool_calls=("search_web",),
        observations_ref="obj://ap-southeast-1/traj/1/obs0.txt",
        cost=Decimal("0.0025"),
    )
    traj = Trajectory(
        task_id="task-001",
        owner_hash="a" * 32,
        region="ap-southeast-1",
        steps=(step,),
        outcome=TrajectoryOutcome.success,
        labels={"domain": "thai_tax"},
        consent_scope=ConsentScope.training_redacted,
    )
    payload = traj.to_payload()
    restored = Trajectory.from_payload(payload)
    assert restored == traj
    assert len(json.dumps(payload)) < 1024


def test_step_rejects_inline_raw_content_and_unconsented_trajectory() -> None:
    with pytest.raises(ValidationError):
        Step(role="user", content_ref="raw inline user prompt without storage ref")

    with pytest.raises(ValidationError):
        Trajectory(
            task_id="task-002",
            owner_hash="b" * 32,
            region="ap-southeast-1",
            consent_scope=ConsentScope.none,
        )
