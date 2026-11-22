"""HttpOnly/SameSite/Secure session cookies and double-submit CSRF protection.

Callers: apps/api/auth and unit tests.
Constraints: Pure Python + FastAPI; constant-time CSRF comparison; <120 LOC.
"""

from __future__ import annotations

import hmac
import secrets
from dataclasses import dataclass

from fastapi import Response

from packages.contracts.errors import AppError, ErrorCode


@dataclass(frozen=True)
class CookieConfig:
    """Session and CSRF cookie configuration."""

    session_cookie_name: str = "manus_session"
    csrf_cookie_name: str = "manus_csrf"
    csrf_header_name: str = "X-CSRF-Token"
    secure: bool = True
    samesite: str = "lax"
    max_age_s: int = 86_400 * 7


def issue_session_cookies(
    response: Response,
    *,
    session_token: str,
    config: CookieConfig | None = None,
) -> str:
    """Set HttpOnly session cookie and readable CSRF double-submit cookie."""
    cfg = config or CookieConfig()
    csrf_token = secrets.token_urlsafe(24)
    response.set_cookie(
        key=cfg.session_cookie_name,
        value=session_token,
        httponly=True,
        secure=cfg.secure,
        samesite=cfg.samesite,  # type: ignore[arg-type]
        max_age=cfg.max_age_s,
        path="/",
    )
    response.set_cookie(
        key=cfg.csrf_cookie_name,
        value=csrf_token,
        httponly=False,
        secure=cfg.secure,
        samesite=cfg.samesite,  # type: ignore[arg-type]
        max_age=cfg.max_age_s,
        path="/",
    )
    return csrf_token


def clear_session_cookies(
    response: Response, *, config: CookieConfig | None = None
) -> None:
    """Delete session and CSRF cookies on logout."""
    cfg = config or CookieConfig()
    response.delete_cookie(cfg.session_cookie_name, path="/")
    response.delete_cookie(cfg.csrf_cookie_name, path="/")


def verify_csrf_double_submit(
    *, cookie_token: str | None, header_token: str | None
) -> None:
    """Verify CSRF header matches CSRF cookie using constant-time comparison."""
    if not cookie_token or not header_token:
        raise AppError(ErrorCode.AUTH_FORBIDDEN, "Missing CSRF token")
    if not hmac.compare_digest(cookie_token, header_token):
        raise AppError(ErrorCode.AUTH_FORBIDDEN, "CSRF token mismatch")
