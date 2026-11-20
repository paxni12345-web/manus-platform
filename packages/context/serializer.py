"""Agent state snapshot and checkpoint JSON serialization with migrations.

Delegates legacy checkpoint schema migration to `contracts.checkpoint`.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

from packages.contracts.checkpoint import (
    CURRENT_STATE_VERSION,
    AgentStateSnapshot,
    Checkpoint,
    migrate_checkpoint,
)
from packages.contracts.common import JsonDict


def _parse_raw_mapping(raw: Mapping[str, Any] | str | bytes) -> dict[str, Any]:
    """Decode JSON string/bytes or shallow-copy a mapping into a dict."""
    if isinstance(raw, bytes):
        parsed = json.loads(raw.decode("utf-8"))
    elif isinstance(raw, str):
        parsed = json.loads(raw)
    else:
        parsed = dict(raw)
    if not isinstance(parsed, Mapping):
        raise ValueError("Serialized payload must decode to a JSON object.")
    return dict(parsed)


def serialize_snapshot(snapshot: AgentStateSnapshot) -> JsonDict:
    """Serialize an `AgentStateSnapshot` into a JSON-compatible dictionary."""
    return snapshot.model_dump(mode="json")


def serialize_snapshot_json(
    snapshot: AgentStateSnapshot, *, indent: int | None = None
) -> str:
    """Serialize an `AgentStateSnapshot` to a JSON string."""
    return snapshot.model_dump_json(indent=indent)


def deserialize_snapshot(raw: Mapping[str, Any] | str | bytes) -> AgentStateSnapshot:
    """Deserialize an `AgentStateSnapshot`, normalizing legacy schema versions."""
    data = _parse_raw_mapping(raw)
    if "version" in data and "state_version" not in data:
        legacy_version = data.pop("version")
        if isinstance(legacy_version, int) and legacy_version < CURRENT_STATE_VERSION:
            data["state_version"] = CURRENT_STATE_VERSION
    version = data.get("state_version")
    if isinstance(version, int) and version < CURRENT_STATE_VERSION:
        data["state_version"] = CURRENT_STATE_VERSION
    return AgentStateSnapshot.model_validate(data)


def serialize_checkpoint(checkpoint: Checkpoint) -> JsonDict:
    """Serialize a `Checkpoint` into a JSON-compatible dictionary."""
    return checkpoint.model_dump(mode="json")


def serialize_checkpoint_json(
    checkpoint: Checkpoint, *, indent: int | None = None
) -> str:
    """Serialize a `Checkpoint` into a JSON string."""
    return checkpoint.model_dump_json(indent=indent)


def deserialize_checkpoint(raw: Mapping[str, Any] | str | bytes) -> Checkpoint:
    """Deserialize a `Checkpoint`, migrating older versions when required."""
    data = _parse_raw_mapping(raw)
    return migrate_checkpoint(data)
