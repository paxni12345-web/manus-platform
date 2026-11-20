"""Unit tests for packages/context/serializer.py."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from packages.context.serializer import (
    deserialize_checkpoint,
    deserialize_snapshot,
    serialize_checkpoint,
    serialize_checkpoint_json,
    serialize_snapshot,
    serialize_snapshot_json,
)
from packages.contracts.checkpoint import (
    CURRENT_STATE_VERSION,
    AgentStateSnapshot,
    Checkpoint,
)
from packages.contracts.common import TaskId
from packages.contracts.llm import LLMMessage, LLMRole, TextBlock
from packages.contracts.plan import Plan, TodoItem, TodoStatus


def _sample_checkpoint() -> Checkpoint:
    task_id = TaskId("01ARZ3NDEKTSV4RRFFQ69G5FAV")
    plan = Plan(
        items=[
            TodoItem(id="1", text="Implement serializer", status=TodoStatus.done),
            TodoItem(id="2", text="Verify migration", status=TodoStatus.in_progress),
        ]
    )
    snapshot = AgentStateSnapshot(
        task_id=task_id,
        plan=plan,
        step_seq=7,
        spent_usd=Decimal("0.42"),
        elapsed_seconds=120,
        notes_summary="PG RLS configured",
        artifacts=["findings/rls.md"],
        messages=[
            LLMMessage(role=LLMRole.user, content=[TextBlock(text="Start migration")]),
            LLMMessage(
                role=LLMRole.assistant,
                content=[TextBlock(text="Checking checkpoint version")],
            ),
        ],
    )
    return Checkpoint(
        task_id=task_id,
        step_seq=7,
        state_version=CURRENT_STATE_VERSION,
        state=snapshot,
        created_at=datetime(2026, 5, 1, 8, 30, tzinfo=UTC),
    )


def test_checkpoint_and_snapshot_round_trip() -> None:
    """Checkpoint and snapshot round-trip cleanly via dict, str, and bytes."""
    checkpoint = _sample_checkpoint()

    as_dict = serialize_checkpoint(checkpoint)
    as_json = serialize_checkpoint_json(checkpoint, indent=2)
    loaded = deserialize_checkpoint(as_dict)
    assert loaded == checkpoint
    assert loaded.state.spent_usd == Decimal("0.42")
    assert loaded.state.notes_summary == "PG RLS configured"
    assert deserialize_checkpoint(as_json) == checkpoint
    assert deserialize_checkpoint(as_json.encode("utf-8")) == checkpoint

    snap_dict = serialize_snapshot(checkpoint.state)
    snap_json = serialize_snapshot_json(checkpoint.state)
    assert deserialize_snapshot(snap_dict) == checkpoint.state
    assert deserialize_snapshot(snap_json) == checkpoint.state


def test_legacy_v0_checkpoint_and_snapshot_migrate_cleanly() -> None:
    """Legacy schema v0 payloads upgrade to CURRENT_STATE_VERSION on load."""
    checkpoint = _sample_checkpoint()
    legacy_cp = serialize_checkpoint(checkpoint)
    legacy_cp["state_version"] = 0
    state_obj = dict(legacy_cp["state"])
    state_obj["version"] = 0
    legacy_cp["state"] = state_obj

    migrated = deserialize_checkpoint(legacy_cp)
    assert migrated.state_version == CURRENT_STATE_VERSION
    assert migrated.step_seq == 7
    assert migrated.state.plan == checkpoint.state.plan
    assert migrated.state.artifacts == ["findings/rls.md"]

    legacy_snap = serialize_snapshot(checkpoint.state)
    legacy_snap["version"] = 0
    migrated_snap = deserialize_snapshot(legacy_snap)
    assert migrated_snap == checkpoint.state
