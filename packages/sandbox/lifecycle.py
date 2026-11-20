"""Sandbox lifecycle state machine and idle/hard TTL expiration checks.

Callers: Sandbox manager, pool manager, reaper job, and lifecycle unit tests.
Constraints: Enforces creating->ready<->busy->idle->stopped->deleted transitions.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime

from packages.config.limits import SANDBOX_HARD_TTL_SECONDS, SANDBOX_IDLE_TTL_SECONDS
from packages.contracts.sandbox import SandboxInfo, SandboxStatus

ALLOWED_SANDBOX_TRANSITIONS: dict[SandboxStatus, frozenset[SandboxStatus]] = {
    SandboxStatus.creating: frozenset(
        {SandboxStatus.ready, SandboxStatus.stopped, SandboxStatus.deleted}
    ),
    SandboxStatus.ready: frozenset(
        {
            SandboxStatus.busy,
            SandboxStatus.idle,
            SandboxStatus.stopped,
            SandboxStatus.deleted,
        }
    ),
    SandboxStatus.busy: frozenset(
        {
            SandboxStatus.ready,
            SandboxStatus.idle,
            SandboxStatus.stopped,
            SandboxStatus.deleted,
        }
    ),
    SandboxStatus.idle: frozenset(
        {
            SandboxStatus.busy,
            SandboxStatus.ready,
            SandboxStatus.stopped,
            SandboxStatus.deleted,
        }
    ),
    SandboxStatus.stopped: frozenset(
        {SandboxStatus.creating, SandboxStatus.ready, SandboxStatus.deleted}
    ),
    SandboxStatus.deleted: frozenset(),
}


class InvalidSandboxTransitionError(ValueError):
    """Raised when attempting an illegal sandbox lifecycle status transition."""


@dataclass(slots=True)
class SandboxLifecycleRecord:
    """Tracks current sandbox status and transition/activity timestamps."""

    sandbox_id: str
    status: SandboxStatus
    created_at: datetime
    last_active_at: datetime
    last_transition_at: datetime
    history: list[tuple[SandboxStatus, SandboxStatus, datetime]] = field(
        default_factory=list
    )

    def transition(
        self, target: SandboxStatus, *, now: datetime | None = None
    ) -> SandboxStatus:
        """Advance state machine to target status or raise on invalid transition."""
        ts = _ensure_utc(now or datetime.now(UTC))
        if self.status == target:
            self.last_active_at = ts
            return target
        transition_status(self.status, target)
        self.history.append((self.status, target, ts))
        self.status = target
        self.last_transition_at = ts
        if target in {SandboxStatus.ready, SandboxStatus.busy}:
            self.last_active_at = ts
        return target

    def touch(self, *, now: datetime | None = None) -> None:
        """Record recent sandbox activity timestamp."""
        self.last_active_at = _ensure_utc(now or datetime.now(UTC))


def _ensure_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def can_transition(current: SandboxStatus, target: SandboxStatus) -> bool:
    """Return True if transitioning from current to target status is allowed."""
    return current == target or target in ALLOWED_SANDBOX_TRANSITIONS[current]


def transition_status(current: SandboxStatus, target: SandboxStatus) -> SandboxStatus:
    """Validate and return target status or raise InvalidSandboxTransitionError."""
    if current == target:
        return target
    if target not in ALLOWED_SANDBOX_TRANSITIONS[current]:
        raise InvalidSandboxTransitionError(
            f"Illegal sandbox transition: {current.value} -> {target.value}"
        )
    return target


def should_idle_stop(
    record: SandboxLifecycleRecord,
    *,
    idle_ttl_s: int = SANDBOX_IDLE_TTL_SECONDS,
    now: datetime | None = None,
) -> bool:
    """Return True when an idle/ready sandbox exceeded the 15-minute idle timeout."""
    if record.status not in {SandboxStatus.ready, SandboxStatus.idle}:
        return False
    ref = _ensure_utc(now or datetime.now(UTC))
    elapsed = (ref - _ensure_utc(record.last_active_at)).total_seconds()
    return elapsed >= float(idle_ttl_s)


def should_hard_expire(
    record: SandboxLifecycleRecord,
    *,
    hard_ttl_s: int = SANDBOX_HARD_TTL_SECONDS,
    now: datetime | None = None,
) -> bool:
    """Return True when a live sandbox exceeded the 4-hour maximum lifetime."""
    if record.status == SandboxStatus.deleted:
        return False
    ref = _ensure_utc(now or datetime.now(UTC))
    elapsed = (ref - _ensure_utc(record.created_at)).total_seconds()
    return elapsed >= float(hard_ttl_s)


def evaluate_expiration(
    info: SandboxInfo,
    *,
    last_active_at: datetime | None = None,
    idle_ttl_s: int = SANDBOX_IDLE_TTL_SECONDS,
    hard_ttl_s: int = SANDBOX_HARD_TTL_SECONDS,
    now: datetime | None = None,
) -> tuple[bool, str | None]:
    """Evaluate hard TTL, explicit expires_at, and idle timeout on a SandboxInfo."""
    ref = _ensure_utc(now or datetime.now(UTC))
    if info.status == SandboxStatus.deleted:
        return False, None
    if info.expires_at is not None and ref >= _ensure_utc(info.expires_at):
        return True, "expires_at"
    created = _ensure_utc(info.created_at)
    if (ref - created).total_seconds() >= float(hard_ttl_s):
        return True, "hard_ttl"
    active_ref = _ensure_utc(last_active_at or created)
    if info.status in {SandboxStatus.ready, SandboxStatus.idle}:
        if (ref - active_ref).total_seconds() >= float(idle_ttl_s):
            return True, "idle_ttl"
    return False, None


__all__ = [
    "ALLOWED_SANDBOX_TRANSITIONS",
    "InvalidSandboxTransitionError",
    "SandboxLifecycleRecord",
    "can_transition",
    "evaluate_expiration",
    "should_hard_expire",
    "should_idle_stop",
    "transition_status",
]
