"""Security test: CSRF double-submit cookie vs header verification."""

from __future__ import annotations

import pytest

from apps.api.auth.session_cookies import verify_csrf_double_submit
from packages.contracts.errors import AppError, ErrorCode


@pytest.mark.security
def test_csrf_double_submit_rejects_missing_or_mismatched_tokens() -> None:
    verify_csrf_double_submit(cookie_token="tok-123", header_token="tok-123")

    for bad_cookie, bad_header in [
        (None, "tok-123"),
        ("tok-123", None),
        ("tok-123", "tok-999"),
        ("", ""),
    ]:
        with pytest.raises(AppError) as exc_info:
            verify_csrf_double_submit(cookie_token=bad_cookie, header_token=bad_header)
        assert exc_info.value.code == ErrorCode.AUTH_FORBIDDEN
