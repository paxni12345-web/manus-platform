"""Compliance evidence runner with tamper-evident append-only hash-chained ledger."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from hashlib import sha256
from typing import Any

from packages.contracts.enterprise import EvidenceRecord
from packages.enterprise.compliance.controls_registry import ControlsRegistry


def _hash_entry(record: EvidenceRecord, prev_hash: str) -> str:
    payload = {
        "prev_hash": prev_hash,
        "org_id": record.org_id,
        "control_id": record.control_id,
        "result": record.result,
        "evidence_key": record.evidence_key,
        "signed_at": record.signed_at.isoformat(),
        "sha256_hash": record.sha256_hash,
        "summary": record.summary,
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode(
        "utf-8"
    )
    return sha256(canonical).hexdigest()


@dataclass(frozen=True, slots=True)
class LedgerEntry:
    """Immutable append-only evidence ledger entry."""

    index: int
    record: EvidenceRecord
    prev_hash: str
    entry_hash: str


class EvidenceLedger:
    """Append-only, hash-chained store for compliance EvidenceRecord objects."""

    def __init__(self) -> None:
        self._entries: list[LedgerEntry] = []

    def append(self, record: EvidenceRecord) -> LedgerEntry:
        """Append a signed EvidenceRecord to the hash-chained ledger."""
        prev_hash = self._entries[-1].entry_hash if self._entries else "0" * 64
        entry_hash = _hash_entry(record, prev_hash)
        entry = LedgerEntry(
            index=len(self._entries),
            record=record,
            prev_hash=prev_hash,
            entry_hash=entry_hash,
        )
        self._entries.append(entry)
        return entry

    def entries(self, org_id: str | None = None) -> tuple[LedgerEntry, ...]:
        """Return a read-only snapshot of ledger entries."""
        if org_id is None:
            return tuple(self._entries)
        return tuple(e for e in self._entries if e.record.org_id == org_id)

    def latest_by_control(self, org_id: str) -> dict[str, EvidenceRecord]:
        """Return the latest EvidenceRecord per control_id for an org."""
        latest: dict[str, EvidenceRecord] = {}
        for entry in self._entries:
            if entry.record.org_id == org_id:
                latest[entry.record.control_id] = entry.record
        return latest

    def verify_integrity(self) -> bool:
        """Verify that no record or chain link in the ledger has been altered."""
        expected_prev = "0" * 64
        for idx, entry in enumerate(self._entries):
            if entry.index != idx or entry.prev_hash != expected_prev:
                return False
            if _hash_entry(entry.record, entry.prev_hash) != entry.entry_hash:
                return False
            expected_prev = entry.entry_hash
        return True


class EvidenceRunner:
    """Executes automated collectors and records signed evidence in the ledger."""

    def __init__(
        self, registry: ControlsRegistry, ledger: EvidenceLedger | None = None
    ) -> None:
        self._registry = registry
        self.ledger = ledger or EvidenceLedger()

    def run_all(
        self,
        org_id: str,
        snapshots: Mapping[str, Mapping[str, Any]] | None = None,
        *,
        framework: str | None = None,
    ) -> list[EvidenceRecord]:
        """Run all automated collectors for enabled controls and append to ledger."""
        snap_map = snapshots or {}
        collected: list[EvidenceRecord] = []
        for entry in self._registry.list_controls(framework=framework):
            if entry.collector is None:
                continue
            ctrl_snap = snap_map.get(entry.control.id, {})
            record = entry.collector.collect(org_id, ctrl_snap)
            self.ledger.append(record)
            collected.append(record)
        return collected


__all__ = ["EvidenceLedger", "EvidenceRunner", "LedgerEntry"]
