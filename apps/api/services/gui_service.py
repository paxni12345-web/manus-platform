"""GUI session orchestration service: lifecycle, limits, IDOR checks, stream tokens.

Callers: apps.api.routers.gui_sessions and tests.unit.api.services.test_gui_service.
Constraints: Depends only on packages.contracts.*, packages.db, stdlib, pydantic.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

from packages.config.settings import get_settings
from packages.contracts.common import TaskId, new_ulid, utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.gui import (
    GuiEnvKind,
    GuiSession,
    GuiSessionState,
    GuiStepRecord,
    GuiTakeoverTrigger,
)

_DEFAULT_STREAM_TTL_SECONDS = 60
_DEFAULT_MAX_ACTIVE_PER_USER = 3


@dataclass
class GuiSessionStore:
    """In-memory state carrier for GUI sessions, owners, and recorded steps."""

    sessions: dict[str, GuiSession] = field(default_factory=dict)
    owners: dict[str, str] = field(default_factory=dict)
    steps: dict[str, list[GuiStepRecord]] = field(default_factory=dict)


def _resolve_signing_secret(explicit: bytes | None) -> bytes:
    if explicit is not None:
        return explicit
    env_secret = os.environ.get("SANDBOX_TOKEN_SECRET") or os.environ.get("JWT_SECRET")
    if env_secret:
        return env_secret.encode("utf-8")
    try:
        settings = get_settings()
        if settings.auth.jwt_secret is not None:
            return settings.auth.jwt_secret.get_secret_value().encode("utf-8")
        app_env = os.environ.get("APP_ENV") or settings.app_env
    except Exception:
        app_env = os.environ.get("APP_ENV", "development")
    if app_env == "production":
        raise AppError(
            ErrorCode.INTERNAL_ERROR,
            "SANDBOX_TOKEN_SECRET or JWT_SECRET must be configured in production.",
        )
    return b"gui-stream-signing-key"


class GuiService:
    """Service managing GUI session lifecycle, ownership, limits, and stream tokens."""

    def __init__(
        self,
        store: GuiSessionStore | None = None,
        *,
        signing_secret: bytes | None = None,
        max_active_per_user: int = _DEFAULT_MAX_ACTIVE_PER_USER,
    ) -> None:
        self._store = store if store is not None else GuiSessionStore()
        self._secret = _resolve_signing_secret(signing_secret)
        self._max_active = max_active_per_user

    def _require_owned(self, session_id: str, user_id: str) -> GuiSession:
        sess = self._store.sessions.get(session_id)
        if sess is None:
            raise AppError(ErrorCode.NOT_FOUND_TASK, "GUI session not found")
        if self._store.owners.get(session_id) != user_id:
            raise AppError(
                ErrorCode.AUTH_FORBIDDEN,
                "You do not have permission to access this GUI session.",
            )
        return sess

    def start_session(
        self,
        *,
        user_id: str,
        task_id: str,
        env_kind: GuiEnvKind = GuiEnvKind.linux_desktop,
        recording_key: str | None = None,
    ) -> GuiSession:
        """Start a new GUI session for `user_id` if under concurrent session limit."""
        active_states = {
            GuiSessionState.starting,
            GuiSessionState.running,
            GuiSessionState.awaiting_approval,
            GuiSessionState.takeover_active,
        }
        active_count = sum(
            1
            for sid, sess in self._store.sessions.items()
            if self._store.owners.get(sid) == user_id and sess.state in active_states
        )
        if active_count >= self._max_active:
            raise AppError(
                ErrorCode.QUOTA_CONCURRENT_LIMIT,
                f"Concurrent GUI session limit ({self._max_active}) reached.",
            )
        session = GuiSession(
            id=new_ulid(),
            task_id=TaskId(task_id),
            env_kind=env_kind,
            state=GuiSessionState.running,
            started_at=utc_now(),
            recording_key=recording_key,
        )
        self._store.sessions[session.id] = session
        self._store.owners[session.id] = user_id
        self._store.steps.setdefault(session.id, [])
        return session

    def get_session(self, session_id: str, user_id: str) -> GuiSession:
        """Return GUI session if owned by `user_id`."""
        return self._require_owned(session_id, user_id)

    def list_sessions(
        self, user_id: str, *, task_id: str | None = None
    ) -> list[GuiSession]:
        """List GUI sessions owned by `user_id`, optionally filtered by `task_id`."""
        items = [
            sess
            for sid, sess in self._store.sessions.items()
            if self._store.owners.get(sid) == user_id
            and (task_id is None or sess.task_id == task_id)
        ]
        items.sort(key=lambda s: s.started_at, reverse=True)
        return items

    def stop_session(self, session_id: str, user_id: str) -> GuiSession:
        """Stop an owned GUI session and record `ended_at`."""
        sess = self._require_owned(session_id, user_id)
        updated = sess.model_copy(
            update={"state": GuiSessionState.stopped, "ended_at": utc_now()}
        )
        self._store.sessions[session_id] = updated
        return updated

    def set_takeover(
        self,
        session_id: str,
        user_id: str,
        *,
        action: str,
        reason: GuiTakeoverTrigger = GuiTakeoverTrigger.manual,
    ) -> GuiSession:
        """Transition owned session between running, awaiting_approval, and takeover."""
        sess = self._require_owned(session_id, user_id)
        if sess.state in {
            GuiSessionState.stopped,
            GuiSessionState.completed,
            GuiSessionState.failed,
        }:
            raise AppError(
                ErrorCode.INVALID_TRANSITION,
                f"Cannot change takeover state when session is {sess.state.value}",
            )
        if action == "takeover":
            next_state = GuiSessionState.takeover_active
            next_reason: GuiTakeoverTrigger | None = reason
        elif action == "pause":
            next_state = GuiSessionState.awaiting_approval
            next_reason = reason
        elif action == "resume":
            next_state = GuiSessionState.running
            next_reason = None
        else:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                f"Unsupported takeover action: {action}",
            )
        updated = sess.model_copy(
            update={"state": next_state, "takeover_reason": next_reason}
        )
        self._store.sessions[session_id] = updated
        return updated

    def issue_stream_token(
        self,
        session_id: str,
        user_id: str,
        *,
        ttl_seconds: int = _DEFAULT_STREAM_TTL_SECONDS,
        now_ts: int | None = None,
    ) -> tuple[str, datetime]:
        """Issue a short-lived HMAC-signed stream token for an owned GUI session."""
        self._require_owned(session_id, user_id)
        if ttl_seconds <= 0 or ttl_seconds > 300:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                "Stream token TTL must be between 1 and 300 seconds.",
            )
        base_ts = int(time.time()) if now_ts is None else now_ts
        exp = base_ts + ttl_seconds
        payload = f"{session_id}:{user_id}:{exp}"
        sig = hmac.new(
            self._secret, payload.encode("utf-8"), hashlib.sha256
        ).hexdigest()
        token = f"{payload}.{sig}"
        return token, datetime.fromtimestamp(exp, tz=UTC)

    def verify_stream_token(
        self,
        token: str,
        session_id: str,
        *,
        now_ts: int | None = None,
    ) -> dict[str, Any]:
        """Verify stream token signature, session binding, and expiration."""
        if "." not in token:
            raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "Malformed stream token.")
        payload, sig = token.rsplit(".", 1)
        expected = hmac.new(
            self._secret, payload.encode("utf-8"), hashlib.sha256
        ).hexdigest()
        if not hmac.compare_digest(sig, expected):
            raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "Invalid stream token.")
        parts = payload.split(":", 2)
        if len(parts) != 3:
            raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "Invalid stream token claims.")
        tok_session_id, tok_user_id, exp_raw = parts
        if tok_session_id != session_id:
            raise AppError(
                ErrorCode.AUTH_FORBIDDEN,
                "Stream token does not match requested GUI session.",
            )
        try:
            exp = int(exp_raw)
        except ValueError as exc:
            raise AppError(
                ErrorCode.AUTH_UNAUTHORIZED, "Invalid stream token expiry."
            ) from exc
        current = int(time.time()) if now_ts is None else now_ts
        if current > exp:
            raise AppError(ErrorCode.AUTH_TOKEN_EXPIRED, "Stream token has expired.")
        sess = self._require_owned(session_id, tok_user_id)
        return {
            "session_id": sess.id,
            "user_id": tok_user_id,
            "state": sess.state.value,
            "expires_at": (
                datetime.fromtimestamp(exp, tz=UTC) + timedelta(seconds=0)
            ).isoformat(),
        }

    def list_steps(self, session_id: str, user_id: str) -> list[GuiStepRecord]:
        """Return recorded GUI steps for an owned session."""
        self._require_owned(session_id, user_id)
        return list(self._store.steps.get(session_id, []))


__all__ = ["GuiService", "GuiSessionStore"]
