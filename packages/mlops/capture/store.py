"""Region-isolated parquet-framed object store and trajectory index."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Final

from packages.contracts.common import utc_now
from packages.contracts.mlops import TrajectoryRef
from packages.mlops.capture.schema import Trajectory

_PARQUET_MAGIC: Final[bytes] = b"PAR1"


class RegionIsolationError(PermissionError):
    """Raised when attempting to read or write trajectories across regions."""


def encode_parquet_frame(payload: dict[str, object]) -> bytes:
    """Encode a JSON payload inside a PAR1 parquet-framed byte container."""
    body = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return _PARQUET_MAGIC + body + _PARQUET_MAGIC


def decode_parquet_frame(raw: bytes) -> dict[str, object]:
    """Decode a PAR1 parquet-framed byte container back to a dictionary."""
    if (
        len(raw) < 8
        or not raw.startswith(_PARQUET_MAGIC)
        or not raw.endswith(_PARQUET_MAGIC)
    ):
        raise ValueError("Invalid PAR1 parquet frame")
    body = raw[4:-4].decode("utf-8")
    data = json.loads(body)
    if not isinstance(data, dict):
        raise ValueError("Parquet frame payload must be a JSON object")
    return data


@dataclass(slots=True)
class ObjectStoreAdapter:
    """Pure-Python in-memory object store partitioned by region."""

    _objects: dict[tuple[str, str], bytes] = field(default_factory=dict)

    def put(self, *, region: str, key: str, data: bytes) -> str:
        """Store bytes under (region, key) and return the storage key."""
        self._objects[(region, key)] = data
        return f"obj://{region}/{key}"

    def get(self, *, region: str, storage_key: str) -> bytes:
        """Retrieve bytes only if storage_key belongs to the requested region."""
        prefix = f"obj://{region}/"
        if not storage_key.startswith(prefix):
            raise RegionIsolationError(
                f"Cross-region access denied for {storage_key!r} from region {region!r}"
            )
        rel_key = storage_key[len(prefix) :]
        if (region, rel_key) not in self._objects:
            raise KeyError(f"Object not found: {storage_key}")
        return self._objects[(region, rel_key)]

    def delete(self, *, region: str, storage_key: str) -> bool:
        """Delete an object within its owning region."""
        prefix = f"obj://{region}/"
        if not storage_key.startswith(prefix):
            raise RegionIsolationError(
                f"Cross-region delete denied for {storage_key!r} from region {region!r}"
            )
        rel_key = storage_key[len(prefix) :]
        return self._objects.pop((region, rel_key), None) is not None


@dataclass(slots=True)
class TrajectoryStore:
    """Stores parquet-framed trajectories and maintains a region-scoped index."""

    object_store: ObjectStoreAdapter = field(default_factory=ObjectStoreAdapter)
    _index: dict[str, TrajectoryRef] = field(default_factory=dict)

    def save(self, trajectory: Trajectory) -> TrajectoryRef:
        """Persist trajectory in its owner region and index its TrajectoryRef."""
        rel_key = f"parquet/{trajectory.id}.parquet"
        frame = encode_parquet_frame(trajectory.to_payload())
        storage_key = self.object_store.put(
            region=trajectory.region, key=rel_key, data=frame
        )
        ref = TrajectoryRef(
            id=trajectory.id,
            task_id=trajectory.task_id,
            owner_hash=trajectory.owner_hash,
            region=trajectory.region,
            consent_scope=trajectory.consent_scope,
            storage_key=storage_key,
            step_count=len(trajectory.steps),
            outcome=trajectory.outcome.value,
            redacted=True,
        )
        self._index[trajectory.id] = ref
        return ref

    def load(self, trajectory_id: str, *, region: str) -> Trajectory:
        """Load a trajectory only if the caller region matches the owner region."""
        ref = self._index[trajectory_id]
        if ref.deleted_at is not None:
            raise KeyError(f"Trajectory {trajectory_id} has been deleted")
        if ref.region != region:
            raise RegionIsolationError(
                f"Cannot read trajectory {trajectory_id} from region {region!r}"
            )
        raw = self.object_store.get(region=region, storage_key=ref.storage_key)
        return Trajectory.from_payload(decode_parquet_frame(raw))

    def get_ref(self, trajectory_id: str) -> TrajectoryRef | None:
        """Return the TrajectoryRef if indexed."""
        return self._index.get(trajectory_id)

    def mark_deleted(self, trajectory_id: str, *, region: str) -> bool:
        """Soft-delete index entry and purge object bytes in its owning region."""
        ref = self._index.get(trajectory_id)
        if ref is None:
            return False
        if ref.region != region:
            raise RegionIsolationError(
                f"Cannot delete trajectory {trajectory_id} from region {region!r}"
            )
        self.object_store.delete(region=region, storage_key=ref.storage_key)
        self._index[trajectory_id] = ref.model_copy(update={"deleted_at": utc_now()})
        return True
