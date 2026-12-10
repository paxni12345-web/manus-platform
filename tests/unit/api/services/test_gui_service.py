"""Unit tests for GuiService: ownership IDOR, concurrent limits, stream tokens."""

from __future__ import annotations

import time

import pytest

from apps.api.services.gui_service import GuiService, GuiSessionStore
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.gui import GuiEnvKind, GuiSessionState, GuiTakeoverTrigger


def test_gui_service_idor_blocks_other_user() -> None:
    """Another user cannot view, stop, takeover, or mint stream tokens for a session."""
    service = GuiService(GuiSessionStore())
    sess = service.start_session(
        user_id="user_a", task_id="task_01", env_kind=GuiEnvKind.linux_desktop
    )

    assert service.get_session(sess.id, "user_a").id == sess.id

    with pytest.raises(AppError) as exc_get:
        service.get_session(sess.id, "user_b")
    assert exc_get.value.code == ErrorCode.AUTH_FORBIDDEN

    with pytest.raises(AppError) as exc_stop:
        service.stop_session(sess.id, "user_b")
    assert exc_stop.value.code == ErrorCode.AUTH_FORBIDDEN

    with pytest.raises(AppError) as exc_tok:
        service.issue_stream_token(sess.id, "user_b")
    assert exc_tok.value.code == ErrorCode.AUTH_FORBIDDEN


def test_gui_service_concurrent_limit_and_stream_token_expiry() -> None:
    """Enforce per-user concurrent session limit and short-lived token expiration."""
    service = GuiService(GuiSessionStore(), max_active_per_user=2)
    s1 = service.start_session(user_id="user_a", task_id="task_1")
    service.start_session(user_id="user_a", task_id="task_2")

    with pytest.raises(AppError) as exc_lim:
        service.start_session(user_id="user_a", task_id="task_3")
    assert exc_lim.value.code == ErrorCode.QUOTA_CONCURRENT_LIMIT

    now = int(time.time())
    token, _exp = service.issue_stream_token(
        s1.id, "user_a", ttl_seconds=30, now_ts=now
    )
    verified = service.verify_stream_token(token, s1.id, now_ts=now + 10)
    assert verified["session_id"] == s1.id

    with pytest.raises(AppError) as exc_exp:
        service.verify_stream_token(token, s1.id, now_ts=now + 31)
    assert exc_exp.value.code == ErrorCode.AUTH_TOKEN_EXPIRED

    taken = service.set_takeover(
        s1.id, "user_a", action="takeover", reason=GuiTakeoverTrigger.captcha
    )
    assert taken.state == GuiSessionState.takeover_active
    assert taken.takeover_reason == GuiTakeoverTrigger.captcha


def test_gui_service_production_secret_resolution(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Production mode requires SANDBOX_TOKEN_SECRET or JWT_SECRET."""
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.delenv("SANDBOX_TOKEN_SECRET", raising=False)
    monkeypatch.delenv("JWT_SECRET", raising=False)
    with pytest.raises(AppError):
        GuiService()

    monkeypatch.setenv("SANDBOX_TOKEN_SECRET", "prod-secret-xyz")
    svc = GuiService()
    sess = svc.start_session(user_id="u1", task_id="t1")
    token, _ = svc.issue_stream_token(sess.id, "u1")
    claims = svc.verify_stream_token(token, sess.id)
    assert claims["session_id"] == sess.id
