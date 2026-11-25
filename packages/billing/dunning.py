"""Dunning workflow for failed payments: warn -> downgrade -> suspend.

Callers: StripeWebhookHandler (invoice.payment_failed/paid) and billing scheduler.
Constraints: Deterministic time-based escalation; payment success resets to ok.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import StrEnum

from packages.contracts.common import utc_now


class DunningStage(StrEnum):
    """Account billing enforcement stages after payment failure."""

    ok = "ok"
    warned = "warned"
    downgraded = "downgraded"
    suspended = "suspended"


@dataclass(frozen=True, slots=True)
class DunningState:
    """Current dunning status for an owner."""

    owner: str
    stage: DunningStage
    first_failed_at: datetime | None = None
    failure_count: int = 0


@dataclass
class DunningService:
    """Evaluates payment failure timelines and transitions owner billing stages."""

    downgrade_after_days: int = 3
    suspend_after_days: int = 7
    _states: dict[str, DunningState] = field(default_factory=dict)

    def get_state(self, owner: str) -> DunningState:
        """Return current DunningState for owner (defaults to ok)."""
        return self._states.get(owner, DunningState(owner=owner, stage=DunningStage.ok))

    def evaluate_stage(
        self,
        first_failed_at: datetime,
        *,
        now: datetime | None = None,
    ) -> DunningStage:
        """Compute stage from elapsed time since first payment failure."""
        current = now or utc_now()
        elapsed = current - first_failed_at
        if elapsed >= timedelta(days=self.suspend_after_days):
            return DunningStage.suspended
        if elapsed >= timedelta(days=self.downgrade_after_days):
            return DunningStage.downgraded
        return DunningStage.warned

    def record_payment_failed(
        self,
        owner: str,
        *,
        at: datetime | None = None,
    ) -> DunningState:
        """Record a failed payment and advance stage according to elapsed time."""
        ts = at or utc_now()
        prev = self.get_state(owner)
        first_at = prev.first_failed_at or ts
        stage = self.evaluate_stage(first_at, now=ts)
        updated = DunningState(
            owner=owner,
            stage=stage,
            first_failed_at=first_at,
            failure_count=prev.failure_count + 1,
        )
        self._states[owner] = updated
        return updated

    def refresh(self, owner: str, *, now: datetime | None = None) -> DunningState:
        """Re-evaluate stage at current time for an owner in dunning."""
        prev = self.get_state(owner)
        if prev.first_failed_at is None or prev.stage == DunningStage.ok:
            return prev
        stage = self.evaluate_stage(prev.first_failed_at, now=now)
        updated = DunningState(
            owner=owner,
            stage=stage,
            first_failed_at=prev.first_failed_at,
            failure_count=prev.failure_count,
        )
        self._states[owner] = updated
        return updated

    def record_payment_succeeded(self, owner: str) -> DunningState:
        """Clear dunning state once payment succeeds."""
        cleared = DunningState(owner=owner, stage=DunningStage.ok)
        self._states[owner] = cleared
        return cleared


__all__ = ["DunningService", "DunningStage", "DunningState"]
