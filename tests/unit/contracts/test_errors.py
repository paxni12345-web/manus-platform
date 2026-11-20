"""Unit tests for canonical ErrorCode mappings and AppError exceptions.

Target: packages/contracts/errors.py.
Constraints: Ensures 100% coverage of ErrorCode -> HTTP status and retryable maps.
"""

from __future__ import annotations

from packages.contracts.errors import (
    ERROR_HTTP_STATUS,
    ERROR_RETRYABLE,
    AppError,
    ErrorCode,
    get_http_status,
    is_retryable_error,
)


def test_every_error_code_has_http_status_and_retryable_flag() -> None:
    """Every ErrorCode member must map to a valid HTTP status and retryable bool."""
    codes = set(ErrorCode)
    assert set(ERROR_HTTP_STATUS) == codes
    assert set(ERROR_RETRYABLE) == codes

    for code in codes:
        status = get_http_status(code)
        retryable = is_retryable_error(code)
        assert 400 <= status <= 599
        assert isinstance(retryable, bool)


def test_expected_status_and_retryable_classifications() -> None:
    """Verify key HTTP status codes and retryability rules from CONTRACTS.md."""
    assert get_http_status(ErrorCode.AUTH_UNAUTHORIZED) == 401
    assert get_http_status(ErrorCode.AUTH_FORBIDDEN) == 403
    assert get_http_status(ErrorCode.QUOTA_EXCEEDED) == 402
    assert get_http_status(ErrorCode.NOT_FOUND_TASK) == 404
    assert get_http_status(ErrorCode.INVALID_TRANSITION) == 409
    assert get_http_status(ErrorCode.VALIDATION_ERROR) == 422
    assert get_http_status(ErrorCode.TOOL_TIMEOUT) == 504
    assert get_http_status(ErrorCode.INTERNAL_ERROR) == 500

    assert is_retryable_error(ErrorCode.TOOL_TIMEOUT) is True
    assert is_retryable_error(ErrorCode.LLM_RATE_LIMITED) is True
    assert is_retryable_error(ErrorCode.LLM_CONTEXT_TOO_LONG) is False
    assert is_retryable_error(ErrorCode.PATH_TRAVERSAL) is False


def test_app_error_to_detail_preserves_safe_metadata() -> None:
    """AppError populates defaults from ErrorCode and converts to ErrorDetail."""
    err = AppError(
        ErrorCode.TOOL_POLICY_DENIED,
        "Blocked access to metadata IP",
        details={"host": "169.254.169.254"},
        hint="Use a public hostname",
        request_id="req-123",
    )
    assert err.http_status == 403
    assert err.retryable is False
    assert str(err) == "Blocked access to metadata IP"

    detail = err.to_detail()
    assert detail.code == ErrorCode.TOOL_POLICY_DENIED
    assert detail.message == "Blocked access to metadata IP"
    assert detail.details == {"host": "169.254.169.254"}
    assert detail.hint == "Use a public hostname"
