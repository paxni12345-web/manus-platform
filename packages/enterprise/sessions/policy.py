"""Enterprise session lifetime, idle timeout, and concurrent device enforcement."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from pydantic import BaseModel, ConfigDict

from packages.contracts.enterprise import SessionPolicy


class SessionTerminationError(PermissionError):
    """Raised when a session is terminated due to age, idle timeout, or device limit."""


class SessionRecord(BaseModel):
    """Active or terminated user session metadata."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    session_id: str
    org_id: str
    user_id: str
    device_id: str
    created_at: datetime
    last_active_at: datetime
    revoked: bool = False


class SessionPolicyEnforcer:
    """Enforces SessionPolicy max age, idle timeout, and concurrent device limits."""

    def __init__(self) -> None:
        self._sessions: dict[str, SessionRecord] = {}

    def create_session(
        self,
        policy: SessionPolicy,
        session_id: str,
        user_id: str,
        device_id: str,
        *,
        evict_oldest: bool = False,
        now: datetime | None = None,
    ) -> SessionRecord:
        """Create a session while enforcing max_concurrent_devices."""
        ts = now or datetime.now(UTC)
        active = self._active_user_sessions(policy.org_id, user_id, policy, ts)
        distinct_devices = {s.device_id for s in active}
        if (
            device_id not in distinct_devices
            and len(distinct_devices) >= policy.max_concurrent_devices
        ):
            if not evict_oldest:
                raise SessionTerminationError(
                    f"Concurrent device limit ({policy.max_concurrent_devices}) "
                    f"exceeded for user {user_id!r}"
                )
            oldest = min(active, key=lambda s: s.last_active_at)
            self._sessions[oldest.session_id] = oldest.model_copy(
                update={"revoked": True}
            )

        record = SessionRecord(
            session_id=session_id,
            org_id=policy.org_id,
            user_id=user_id,
            device_id=device_id,
            created_at=ts,
            last_active_at=ts,
        )
        self._sessions[session_id] = record
        return record

    def validate_session(
        self,
        policy: SessionPolicy,
        session_id: str,
        *,
        touch: bool = True,
        now: datetime | None = None,
    ) -> SessionRecord:
        """Validate session age and idle timeout; terminate if exceeded."""
        record = self._sessions.get(session_id)
        if record is None or record.revoked:
            raise SessionTerminationError(f"Session {session_id!r} is not active")
        ts = now or datetime.now(UTC)
        if ts - record.created_at > timedelta(minutes=policy.max_age_minutes):
            self._sessions[session_id] = record.model_copy(update={"revoked": True})
            raise SessionTerminationError(
                f"Session {session_id!r} exceeded max_age_minutes"
            )
        if ts - record.last_active_at > timedelta(minutes=policy.idle_timeout_minutes):
            self._sessions[session_id] = record.model_copy(update={"revoked": True})
            raise SessionTerminationError(
                f"Session {session_id!r} exceeded idle_timeout_minutes"
            )
        if touch:
            record = record.model_copy(update={"last_active_at": ts})
            self._sessions[session_id] = record
        return record

    def get_session(self, session_id: str) -> SessionRecord | None:
        """Return the stored SessionRecord if present."""
        return self._sessions.get(session_id)

    def _active_user_sessions(
        self,
        org_id: str,
        user_id: str,
        policy: SessionPolicy,
        now: datetime,
    ) -> list[SessionRecord]:
        active: list[SessionRecord] = []
        for sid, rec in list(self._sessions.items()):
            if rec.org_id != org_id or rec.user_id != user_id or rec.revoked:
                continue
            if now - rec.created_at > timedelta(
                minutes=policy.max_age_minutes
            ) or now - rec.last_active_at > timedelta(
                minutes=policy.idle_timeout_minutes
            ):
                self._sessions[sid] = rec.model_copy(update={"revoked": True})
                continue
            active.append(rec)
        return active
