"""Legal hold deletion enforcement with configurable conflict precedence & logging."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Protocol

from packages.enterprise.legal.legal_hold import LegalHoldRegistry


class DeletionSource(StrEnum):
    """Origin of a deletion request."""

    retention = "retention"
    pdpa_erasure = "pdpa_erasure"
    user_delete = "user_delete"


class PrecedenceMode(StrEnum):
    """Admin-configurable conflict resolution between legal hold and PDPA/retention."""

    legal_hold_first = "legal_hold_first"
    pdpa_statutory_override = "pdpa_statutory_override"


class EnforcementLogSink(Protocol):
    """Port for recording hold enforcement decisions without DB coupling."""

    def record_decision(self, entry: Mapping[str, Any]) -> None:
        """Persist or emit a deletion decision audit entry."""
        ...


@dataclass(frozen=True, slots=True)
class DeletionDecision:
    """Outcome of evaluating a deletion request against active legal holds."""

    allowed: bool
    source: DeletionSource
    precedence_mode: PrecedenceMode
    blocking_hold_ids: tuple[str, ...]
    reason: str
    decided_at: datetime


class HoldEnforcementService:
    """Blocks retention, PDPA, and user deletions when covered by active legal holds."""

    def __init__(
        self,
        registry: LegalHoldRegistry,
        *,
        precedence_mode: PrecedenceMode = PrecedenceMode.legal_hold_first,
        log_sink: EnforcementLogSink | None = None,
    ) -> None:
        self._registry = registry
        self._precedence_mode = precedence_mode
        self._log_sink = log_sink
        self.decision_log: list[DeletionDecision] = []

    def evaluate_deletion(
        self,
        *,
        org_id: str,
        source: DeletionSource,
        user_id: str | None = None,
        content: str = "",
        created_at: datetime | None = None,
        pdpa_statutory_override_approved: bool = False,
    ) -> DeletionDecision:
        """Decide whether deletion is allowed or blocked by active legal holds."""
        holds = self._registry.matching_holds(
            org_id=org_id,
            user_id=user_id,
            content=content,
            created_at=created_at,
        )
        hold_ids = tuple(h.hold_id for h in holds)
        now = datetime.now(tz=UTC)

        if not holds:
            decision = DeletionDecision(
                allowed=True,
                source=source,
                precedence_mode=self._precedence_mode,
                blocking_hold_ids=(),
                reason=f"No active legal holds; {source.value} deletion permitted.",
                decided_at=now,
            )
        elif (
            source == DeletionSource.pdpa_erasure
            and self._precedence_mode == PrecedenceMode.pdpa_statutory_override
            and pdpa_statutory_override_approved
        ):
            decision = DeletionDecision(
                allowed=True,
                source=source,
                precedence_mode=self._precedence_mode,
                blocking_hold_ids=hold_ids,
                reason=(
                    "PDPA statutory override approved under "
                    f"{self._precedence_mode.value}; holds={hold_ids}."
                ),
                decided_at=now,
            )
        else:
            decision = DeletionDecision(
                allowed=False,
                source=source,
                precedence_mode=self._precedence_mode,
                blocking_hold_ids=hold_ids,
                reason=(
                    f"Blocked {source.value} deletion due to active legal holds "
                    f"{hold_ids} (precedence={self._precedence_mode.value})."
                ),
                decided_at=now,
            )

        self.decision_log.append(decision)
        if self._log_sink is not None:
            self._log_sink.record_decision(
                {
                    "org_id": org_id,
                    "allowed": decision.allowed,
                    "source": decision.source.value,
                    "precedence_mode": decision.precedence_mode.value,
                    "blocking_hold_ids": list(decision.blocking_hold_ids),
                    "reason": decision.reason,
                    "decided_at": decision.decided_at.isoformat(),
                }
            )
        return decision


__all__ = [
    "DeletionDecision",
    "DeletionSource",
    "EnforcementLogSink",
    "HoldEnforcementService",
    "PrecedenceMode",
]
