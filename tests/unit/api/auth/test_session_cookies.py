"""Unit tests for apps/api/auth/session_cookies.py."""

from __future__ import annotations

import pytest
from fastapi import Response

from apps.api.auth.session_cookies import (
    clear_session_cookies,
    issue_session_cookies,
    verify_csrf_double_submit,
)
from packages.contracts.errors import AppError


def test_session_cookies_issue_clear_and_csrf_verify() -> None:
    """Sets HttpOnly session + CSRF cookies and verifies double-submit tokens."""
    resp = Response()
    csrf = issue_session_cookies(resp, session_token="sess-123")
    set_cookies = "\n".join(resp.headers.getlist("set-cookie"))
    assert "manus_session=sess-123" in set_cookies
    assert "HttpOnly" in set_cookies
    assert f"manus_csrf={csrf}" in set_cookies

    verify_csrf_double_submit(cookie_token=csrf, header_token=csrf)
    with pytest.raises(AppError):
        verify_csrf_double_submit(cookie_token=csrf, header_token="wrong")

    resp2 = Response()
    clear_session_cookies(resp2)
    assert len(resp2.headers.getlist("set-cookie")) == 2
