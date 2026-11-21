"""Sandbox-side takeover state machine (requested -> active -> released/expired).

Callers: toolserver takeover router, input_injector, and unit tests.
Constraints: Uses packages.contracts.takeover state transitions; zero DB imports.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import cast

from packages.contracts.common import TaskId
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.takeover import (
    TakeoverReason,
    TakeoverRequest,
    TakeoverState,
    validate_takeover_transition,
)


@dataclass
class TakeoverSession:
    """In-memory state of the sandbox's active or pending takeover request."""

    request: TakeoverRequest
    message: str = ""
    token: str = ""


@dataclass
class TakeoverStateMachine:
    """Tracks human browser takeover lifecycle and enforces transition + TTL rules."""

    _now: Callable[[], datetime] = field(default=lambda: datetime.now(UTC))
    _session: TakeoverSession | None = None

    @property
    def session(self) -> TakeoverSession | None:
        """Return current takeover session (checking expiry automatically)."""
        self.check_expiry()
        return self._session

    @property
    def state(self) -> TakeoverState | None:
        """Return current state or None if no takeover has been requested."""
        sess = self.session
        return sess.request.state if sess else None

    @property
    def is_active(self) -> bool:
        """Return True iff takeover is currently in active human control."""
        return self.state == TakeoverState.active

    def request_takeover(
        self,
        *,
        task_id: str,
        reason: TakeoverReason | str,
        url: str,
        message: str = "",
        timeout_s: int = 300,
        token: str = "",
    ) -> TakeoverSession:
        """Create a new takeover request in `requested` state."""
        if self._session and self.state in (
            TakeoverState.requested,
            TakeoverState.active,
        ):
            raise AppError(
                ErrorCode.TAKEOVER_CONFLICT,
                "A takeover session is already open",
                details={"state": self._session.request.state.value},
            )
        bounded_ttl = max(1, min(900, int(timeout_s)))
        req = TakeoverRequest(
            task_id=cast(TaskId, task_id),
            reason=TakeoverReason(reason),
            url=url or "about:blank",
            expires_at=self._now() + timedelta(seconds=bounded_ttl),
            state=TakeoverState.requested,
        )
        self._session = TakeoverSession(request=req, message=message, token=token)
        return self._session

    def activate(self) -> TakeoverSession:
        """Transition `requested` -> `active`."""
        sess = self._require_session()
        nxt = validate_takeover_transition(sess.request.state, TakeoverState.active)
        sess.request = sess.request.model_copy(update={"state": nxt})
        return sess

    def release(self) -> TakeoverSession:
        """Transition `requested` or `active` -> `released`."""
        sess = self._require_session()
        nxt = validate_takeover_transition(sess.request.state, TakeoverState.released)
        sess.request = sess.request.model_copy(update={"state": nxt})
        return sess

    def check_expiry(self) -> bool:
        """Expire open session if past `expires_at`; returns True if expired."""
        if self._session is None:
            return False
        st = self._session.request.state
        if st in (TakeoverState.requested, TakeoverState.active) and (
            self._now() >= self._session.request.expires_at
        ):
            self._session.request = self._session.request.model_copy(
                update={"state": TakeoverState.expired}
            )
            return True
        return st == TakeoverState.expired

    def _require_session(self) -> TakeoverSession:
        self.check_expiry()
        if self._session is None:
            raise AppError(
                ErrorCode.TAKEOVER_CONFLICT,
                "No takeover request exists",
            )
        return self._session
