"""Background worker running compliance evidence collectors on schedule.

Callers: apps.worker.main and test_evidence_worker.
Constraints: Failure of one collector MUST NOT stop remaining collectors.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from typing import Any

from packages.contracts.common import utc_now
from packages.contracts.enterprise import EvidenceRecord

CollectorFn = Callable[[str], Awaitable[dict[str, Any]] | dict[str, Any]]


@dataclass(frozen=True, slots=True)
class CollectorSpec:
    """Registered compliance control collector."""

    control_id: str
    fn: CollectorFn


@dataclass(frozen=True, slots=True)
class EvidenceBatchResult:
    """Summary of one collector sweep for an organization."""

    records: list[EvidenceRecord]
    errors: dict[str, str]


class EvidenceWorker:
    """Executes compliance collectors independently and signs evidence."""

    def __init__(self, collectors: Sequence[CollectorSpec]) -> None:
        self._collectors = list(collectors)

    async def run_for_org(self, org_id: str) -> EvidenceBatchResult:
        """Run every collector for `org_id`, isolating per-collector failures."""
        records: list[EvidenceRecord] = []
        errors: dict[str, str] = {}
        for spec in self._collectors:
            try:
                raw = spec.fn(org_id)
                payload = await raw if hasattr(raw, "__await__") else raw
                digest = hashlib.sha256(
                    json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
                ).hexdigest()
                now = utc_now()
                records.append(
                    EvidenceRecord(
                        org_id=org_id,
                        control_id=spec.control_id,
                        result="pass" if payload.get("ok", True) else "fail",
                        evidence_key=f"evidence/{org_id}/{spec.control_id}/{int(now.timestamp())}.json",
                        signed_at=now,
                        sha256_hash=digest,
                        summary=str(payload.get("summary", "")),
                    )
                )
            except Exception as exc:  # noqa: BLE001 - isolate collector failure
                errors[spec.control_id] = str(exc)
        return EvidenceBatchResult(records=records, errors=errors)


__all__ = ["CollectorSpec", "EvidenceBatchResult", "EvidenceWorker"]
