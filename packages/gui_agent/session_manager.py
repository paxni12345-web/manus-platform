"""Multi-session registry enforcing per-user concurrency limits and timeouts."""

from __future__ import annotations

from datetime import datetime, timedelta

from packages.contracts.common import TaskId, utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.gui import GuiEnvKind, GuiSession, GuiSessionState

_TERMINAL_STATES: frozenset[GuiSessionState] = frozenset(
    {GuiSessionState.completed, GuiSessionState.failed, GuiSessionState.stopped}
)


class GuiSessionManager:
    """Tracks active GUI sessions, enforces per-user limits, and reaps idle sessions."""

    def __init__(
        self,
        *,
        max_sessions_per_user: int = 3,
        idle_timeout_seconds: int = 600,
        max_duration_seconds: int = 3600,
    ) -> None:
        self._max_per_user = max_sessions_per_user
        self._idle_timeout = timedelta(seconds=idle_timeout_seconds)
        self._max_duration = timedelta(seconds=max_duration_seconds)
        self._sessions: dict[str, GuiSession] = {}
        self._owners: dict[str, str] = {}
        self._last_activity: dict[str, datetime] = {}

    def create_session(
        self,
        *,
        user_id: str,
        task_id: TaskId,
        env_kind: GuiEnvKind = GuiEnvKind.linux_desktop,
        now: datetime | None = None,
    ) -> GuiSession:
        """Create a new GUI session if the user is below their concurrent limit."""
        active = self.list_active_for_user(user_id)
        if len(active) >= self._max_per_user:
            raise AppError(
                ErrorCode.QUOTA_CONCURRENT_LIMIT,
                f"User '{user_id}' exceeded concurrent GUI session limit "
                f"({self._max_per_user})",
            )
        ts = now or utc_now()
        session = GuiSession(
            task_id=task_id,
            env_kind=env_kind,
            state=GuiSessionState.running,
            started_at=ts,
        )
        self._sessions[session.id] = session
        self._owners[session.id] = user_id
        self._last_activity[session.id] = ts
        return session

    def get(self, session_id: str) -> GuiSession | None:
        """Return session by ID if present."""
        return self._sessions.get(session_id)

    def update(self, session: GuiSession, *, now: datetime | None = None) -> GuiSession:
        """Persist updated session state and refresh activity timestamp."""
        self._sessions[session.id] = session
        self._last_activity[session.id] = now or utc_now()
        return session

    def touch(self, session_id: str, *, now: datetime | None = None) -> None:
        """Update last activity timestamp for an active session."""
        if session_id in self._sessions:
            self._last_activity[session_id] = now or utc_now()

    def close_session(
        self,
        session_id: str,
        *,
        state: GuiSessionState = GuiSessionState.stopped,
        now: datetime | None = None,
    ) -> GuiSession:
        """Transition a session to a terminal state."""
        session = self._sessions.get(session_id)
        if session is None:
            raise AppError(
                ErrorCode.NOT_FOUND_TASK,
                f"GUI session '{session_id}' not found",
            )
        closed = session.model_copy(
            update={"state": state, "ended_at": now or utc_now()}
        )
        self._sessions[session_id] = closed
        return closed

    def list_active_for_user(self, user_id: str) -> tuple[GuiSession, ...]:
        """Return all non-terminal sessions owned by user_id."""
        return tuple(
            sess
            for sid, sess in self._sessions.items()
            if self._owners.get(sid) == user_id and sess.state not in _TERMINAL_STATES
        )

    def reap_expired(self, *, now: datetime | None = None) -> list[GuiSession]:
        """Close and return sessions that exceeded idle or max-duration limits."""
        current = now or utc_now()
        reaped: list[GuiSession] = []
        for sid, sess in list(self._sessions.items()):
            if sess.state in _TERMINAL_STATES:
                continue
            last = self._last_activity.get(sid, sess.started_at)
            if (current - last) >= self._idle_timeout or (
                current - sess.started_at
            ) >= self._max_duration:
                reaped.append(
                    self.close_session(sid, state=GuiSessionState.stopped, now=current)
                )
        return reaped
