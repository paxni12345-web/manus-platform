"""Bridge between GUI agent sessions and the E5 browser/desktop takeover contract."""

from __future__ import annotations

from datetime import timedelta
from typing import Final

from packages.contracts.common import TaskId, utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.gui import GuiSession, GuiSessionState, GuiTakeoverTrigger
from packages.contracts.takeover import (
    TakeoverReason,
    TakeoverRequest,
    TakeoverState,
    validate_takeover_transition,
)

_TRIGGER_TO_REASON: Final[dict[GuiTakeoverTrigger, TakeoverReason]] = {
    GuiTakeoverTrigger.captcha: TakeoverReason.captcha,
    GuiTakeoverTrigger.login: TakeoverReason.login,
    GuiTakeoverTrigger.otp: TakeoverReason.two_fa,
    GuiTakeoverTrigger.payment: TakeoverReason.manual,
    GuiTakeoverTrigger.manual: TakeoverReason.manual,
}


def trigger_to_takeover_reason(trigger: GuiTakeoverTrigger) -> TakeoverReason:
    """Map a GuiTakeoverTrigger to the canonical E5 TakeoverReason."""
    return _TRIGGER_TO_REASON[trigger]


class TakeoverBridge:
    """Manages E5 TakeoverRequest state transitions for GUI sessions."""

    def __init__(self, default_ttl_seconds: int = 300) -> None:
        self._default_ttl = timedelta(seconds=default_ttl_seconds)
        self._requests: dict[str, TakeoverRequest] = {}

    def request_takeover(
        self,
        session: GuiSession,
        trigger: GuiTakeoverTrigger,
        *,
        url: str = "gui://desktop",
        ttl_seconds: int | None = None,
    ) -> tuple[GuiSession, TakeoverRequest]:
        """Create a TakeoverRequest and transition the session to takeover_active."""
        ttl = (
            timedelta(seconds=ttl_seconds)
            if ttl_seconds is not None
            else self._default_ttl
        )
        req = TakeoverRequest(
            task_id=TaskId(session.task_id),
            reason=trigger_to_takeover_reason(trigger),
            url=url or "gui://desktop",
            expires_at=utc_now() + ttl,
            state=TakeoverState.requested,
        )
        self._requests[session.id] = req
        updated_session = session.model_copy(
            update={
                "state": GuiSessionState.takeover_active,
                "takeover_reason": trigger,
            }
        )
        return updated_session, req

    def activate_takeover(self, session_id: str) -> TakeoverRequest:
        """Transition a requested takeover to active when the operator connects."""
        req = self._get_or_raise(session_id)
        if utc_now() >= req.expires_at:
            self.expire_takeover(session_id)
            raise AppError(
                ErrorCode.TAKEOVER_EXPIRED,
                f"Takeover request for session {session_id} has expired",
            )
        next_state = validate_takeover_transition(req.state, TakeoverState.active)
        updated = req.model_copy(update={"state": next_state})
        self._requests[session_id] = updated
        return updated

    def release_takeover(
        self, session: GuiSession
    ) -> tuple[GuiSession, TakeoverRequest]:
        """Return control from the human operator back to the GUI agent."""
        req = self._get_or_raise(session.id)
        next_state = validate_takeover_transition(req.state, TakeoverState.released)
        updated_req = req.model_copy(update={"state": next_state})
        self._requests[session.id] = updated_req
        updated_session = session.model_copy(
            update={
                "state": GuiSessionState.running,
                "takeover_reason": None,
            }
        )
        return updated_session, updated_req

    def expire_takeover(self, session_id: str) -> TakeoverRequest:
        """Mark a pending or active takeover request as expired."""
        req = self._get_or_raise(session_id)
        next_state = validate_takeover_transition(req.state, TakeoverState.expired)
        updated = req.model_copy(update={"state": next_state})
        self._requests[session_id] = updated
        return updated

    def get_request(self, session_id: str) -> TakeoverRequest | None:
        """Return the current TakeoverRequest for a session, if any."""
        return self._requests.get(session_id)

    def _get_or_raise(self, session_id: str) -> TakeoverRequest:
        req = self._requests.get(session_id)
        if req is None:
            raise AppError(
                ErrorCode.TAKEOVER_CONFLICT,
                f"No takeover request found for session {session_id}",
            )
        return req
