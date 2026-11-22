"""Checker protocol, metadata, and registry for verification checkers.

Callers: Builtin checkers, blind verifier, repair loop, unit tests.
Constraints: Duplicate checker IDs raise ValueError; low-risk/cheap checkers run first.
"""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal
from pathlib import Path
from typing import Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.verify import (
    CheckerRisk,
    CheckResult,
    CriteriaItem,
    EvidenceRef,
)

_RISK_ORDER: dict[CheckerRisk, int] = {
    CheckerRisk.low: 0,
    CheckerRisk.medium: 1,
    CheckerRisk.high: 2,
}


class CheckerMeta(BaseModel):
    """Metadata describing a registered verification checker."""

    model_config = ConfigDict(frozen=True)

    id: str = Field(min_length=1, max_length=128)
    risk: CheckerRisk = CheckerRisk.low
    est_cost_usd: Decimal = Field(default=Decimal("0"), ge=Decimal("0"))
    timeout_s: float = Field(default=10.0, gt=0.0)
    description: str = Field(default="", max_length=500)


@runtime_checkable
class CheckerProtocol(Protocol):
    """Protocol implemented by all deterministic checkers and judge adapters."""

    @property
    def meta(self) -> CheckerMeta:
        """Return immutable metadata for this checker."""
        ...

    async def check(
        self,
        criterion: CriteriaItem,
        evidence: Sequence[EvidenceRef],
        workspace_root: Path | None = None,
    ) -> CheckResult:
        """Evaluate a criterion against collected evidence."""
        ...


class CheckerRegistry:
    """Registry of verification checkers keyed by unique checker ID."""

    def __init__(self) -> None:
        self._checkers: dict[str, CheckerProtocol] = {}

    def register(self, checker: CheckerProtocol) -> None:
        """Register a checker; raises ValueError on duplicate checker ID."""
        checker_id = checker.meta.id
        if checker_id in self._checkers:
            raise ValueError(f"Duplicate checker id: {checker_id!r}")
        self._checkers[checker_id] = checker

    def get(self, checker_id: str) -> CheckerProtocol:
        """Return registered checker by ID, raising KeyError if missing."""
        if checker_id not in self._checkers:
            raise KeyError(f"Unknown checker id: {checker_id!r}")
        return self._checkers[checker_id]

    def get_optional(self, checker_id: str) -> CheckerProtocol | None:
        """Return registered checker by ID, or None if not registered."""
        return self._checkers.get(checker_id)

    def has(self, checker_id: str) -> bool:
        """Return True if checker_id is registered."""
        return checker_id in self._checkers

    def list_metas(self, *, risk: CheckerRisk | None = None) -> list[CheckerMeta]:
        """List metadata of registered checkers, optionally filtered by risk."""
        metas = [c.meta for c in self._checkers.values()]
        if risk is not None:
            metas = [m for m in metas if m.risk == risk]
        return sorted(
            metas,
            key=lambda m: (_RISK_ORDER[m.risk], m.est_cost_usd, m.id),
        )

    def ordered_for_execution(
        self, checker_ids: Sequence[str]
    ) -> list[CheckerProtocol]:
        """Return registered checkers ordered by lowest risk, then lowest cost."""
        found = [self._checkers[cid] for cid in checker_ids if cid in self._checkers]
        return sorted(
            found,
            key=lambda c: (_RISK_ORDER[c.meta.risk], c.meta.est_cost_usd, c.meta.id),
        )


__all__ = ["CheckerMeta", "CheckerProtocol", "CheckerRegistry"]
