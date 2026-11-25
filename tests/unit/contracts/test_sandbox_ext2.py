"""Unit tests for packages/contracts/sandbox_ext2.py."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from pydantic import ValidationError

from packages.contracts.sandbox_ext2 import (
    BranchSpec,
    BranchState,
    PoolProfile,
    PreviewSpec,
    SnapshotRef,
    TimelineEntry,
)


def test_sandbox_ext2_contracts_round_trip() -> None:
    snap = SnapshotRef(
        task_id="tsk_01",
        step_seq=3,
        storage_key="s3://bucket/tsk_01/step_3.tar.zst",
        size_bytes=4096,
        file_count=12,
    )
    branch = BranchSpec(
        task_id="tsk_01",
        snapshot_id=snap.snapshot_id,
        budget_usd=Decimal("1.250000"),
        spent_usd=Decimal("0.100000"),
        score=0.92,
        label="variant-a",
    )
    timeline = TimelineEntry(
        step_seq=3,
        event_id="evt_03",
        snapshot_id=snap.snapshot_id,
        branch_id=branch.branch_id,
        tool_name="file_write",
        label="Write summary",
    )
    preview = PreviewSpec(
        task_id="tsk_01",
        owner_id="usr_01",
        port=3000,
        target_url="http://127.0.0.1:3000",
        token_hash="a" * 32,
        expires_at=datetime.now(UTC) + timedelta(minutes=30),
    )
    profile = PoolProfile(name="gpu-ml", tier="gpu", gpu_count=1, gpu_type="T4")

    assert BranchSpec.model_validate_json(branch.model_dump_json()) == branch
    assert SnapshotRef.model_validate(snap.model_dump()) == snap
    assert TimelineEntry.model_validate(timeline.model_dump()) == timeline
    assert PreviewSpec.model_validate(preview.model_dump()) == preview
    assert PoolProfile.model_validate(profile.model_dump()) == profile
    assert branch.state is BranchState.pending


def test_sandbox_ext2_rejects_float_money_and_privileged_port() -> None:
    with pytest.raises(ValidationError):
        BranchSpec(task_id="tsk_01", snapshot_id="sn_1", budget_usd=1.5)  # type: ignore[arg-type]
    with pytest.raises(ValidationError):
        PreviewSpec(
            task_id="tsk_01",
            owner_id="usr_01",
            port=80,
            target_url="http://127.0.0.1:80",
            token_hash="b" * 32,
            expires_at=datetime.now(UTC),
        )
