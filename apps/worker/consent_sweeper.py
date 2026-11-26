"""Periodic sweeper removing/flagging MLOps trajectories after consent revocation.

Callers: apps.worker.main and test_consent_sweeper.
Constraints: Must purge revoked items and update dataset lineage within SLA.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from packages.contracts.common import utc_now
from packages.db.repositories.mlops_repo import MLOpsRepository


@dataclass(frozen=True, slots=True)
class ConsentRevocationItem:
    """Pending user consent revocation to be enforced across MLOps storage."""

    owner_hash: str
    revoked_at: datetime
    sla_seconds: int = 300


@dataclass(frozen=True, slots=True)
class ConsentSweepResult:
    """Summary of a consent sweep pass including any SLA breaches."""

    revoked_trajectories: int
    sla_breaches: list[str]
    swept_at: datetime


class ConsentSweeper:
    """Sweeps revoked consent records, purges trajectories, and flags SLA breaches."""

    def __init__(self, repo: MLOpsRepository) -> None:
        self._repo = repo

    async def sweep(
        self,
        revocations: list[ConsentRevocationItem],
        *,
        now: datetime | None = None,
    ) -> ConsentSweepResult:
        """Process consent revocations and return counts and any SLA violations."""
        current = now or utc_now()
        total_removed = 0
        breaches: list[str] = []

        for item in revocations:
            elapsed = (current - item.revoked_at).total_seconds()
            if elapsed > item.sla_seconds:
                breaches.append(item.owner_hash)
            removed = await self._repo.revoke_by_owner(item.owner_hash)
            total_removed += removed

        return ConsentSweepResult(
            revoked_trajectories=total_removed,
            sla_breaches=breaches,
            swept_at=current,
        )


__all__ = ["ConsentRevocationItem", "ConsentSweepResult", "ConsentSweeper"]
