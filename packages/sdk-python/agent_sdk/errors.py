"""Error taxonomy and HTTP/code mapping for the Python SDK."""

from __future__ import annotations

from typing import Any


class AgentSDKError(Exception):
    """Base exception for all SDK HTTP and transport failures."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "INTERNAL_ERROR",
        status_code: int = 500,
        retryable: bool = False,
        request_id: str | None = None,
        hint: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.retryable = retryable
        self.request_id = request_id
        self.hint = hint
        self.details = details or {}


class AuthenticationError(AgentSDKError):
    """Raised on 401 or AUTH_UNAUTHORIZED / AUTH_TOKEN_EXPIRED."""


class ForbiddenError(AgentSDKError):
    """Raised on 403 or permission/policy denial."""


class QuotaExceededError(AgentSDKError):
    """Raised on 402 or QUOTA_EXCEEDED."""


class RateLimitedError(AgentSDKError):
    """Raised on 429 or RATE_LIMITED / LLM_RATE_LIMITED."""


class NotFoundError(AgentSDKError):
    """Raised on 404 or NOT_FOUND_TASK / NOT_FOUND_FILE."""


class ConflictError(AgentSDKError):
    """Raised on 409 / 410 or INVALID_TRANSITION."""


class ValidationError(AgentSDKError):
    """Raised on 400 / 422 or VALIDATION_ERROR."""


class ServerError(AgentSDKError):
    """Raised on 5xx responses or upstream unavailability."""


_CODE_MAP: dict[str, type[AgentSDKError]] = {
    "AUTH_UNAUTHORIZED": AuthenticationError,
    "AUTH_TOKEN_EXPIRED": AuthenticationError,
    "TRIGGER_SIGNATURE_INVALID": AuthenticationError,
    "AUTH_FORBIDDEN": ForbiddenError,
    "TOOL_POLICY_DENIED": ForbiddenError,
    "ORG_PERMISSION_DENIED": ForbiddenError,
    "SKILL_SIGNATURE_INVALID": ForbiddenError,
    "SKILL_POLICY_REJECTED": ForbiddenError,
    "QUOTA_EXCEEDED": QuotaExceededError,
    "RATE_LIMITED": RateLimitedError,
    "QUOTA_CONCURRENT_LIMIT": RateLimitedError,
    "LLM_RATE_LIMITED": RateLimitedError,
    "SCHEDULE_QUOTA_EXCEEDED": RateLimitedError,
    "NOT_FOUND_TASK": NotFoundError,
    "NOT_FOUND_FILE": NotFoundError,
    "MEMORY_NOT_FOUND": NotFoundError,
    "INVALID_TRANSITION": ConflictError,
    "TOOL_NEEDS_APPROVAL": ConflictError,
    "TAKEOVER_CONFLICT": ConflictError,
    "TAKEOVER_EXPIRED": ConflictError,
    "VALIDATION_ERROR": ValidationError,
    "PATH_TRAVERSAL": ValidationError,
    "LLM_CONTEXT_TOO_LONG": ValidationError,
    "SANDBOX_UNAVAILABLE": ServerError,
    "SANDBOX_TIMEOUT": ServerError,
    "LLM_OVERLOADED": ServerError,
    "INTERNAL_ERROR": ServerError,
}

_STATUS_MAP: dict[int, type[AgentSDKError]] = {
    400: ValidationError,
    401: AuthenticationError,
    402: QuotaExceededError,
    403: ForbiddenError,
    404: NotFoundError,
    409: ConflictError,
    410: ConflictError,
    422: ValidationError,
    429: RateLimitedError,
}


def error_from_response(
    status_code: int,
    payload: dict[str, Any] | None = None,
    fallback_message: str = "API request failed",
) -> AgentSDKError:
    """Construct the most specific ``AgentSDKError`` from an HTTP response."""
    data = payload or {}
    raw_code = data.get("code")
    code = str(raw_code) if raw_code else "INTERNAL_ERROR"
    message = str(data.get("message") or data.get("detail") or fallback_message)
    retryable = bool(data.get("retryable", status_code in {429, 502, 503, 504}))
    request_id_raw = data.get("request_id")
    request_id = str(request_id_raw) if request_id_raw is not None else None
    hint_raw = data.get("hint")
    hint = str(hint_raw) if hint_raw is not None else None
    raw_details = data.get("details")
    details = dict(raw_details) if isinstance(raw_details, dict) else {}

    exc_cls = (_CODE_MAP.get(str(raw_code)) if raw_code else None) or _STATUS_MAP.get(
        status_code
    )
    if exc_cls is None:
        exc_cls = ServerError if status_code >= 500 else AgentSDKError

    return exc_cls(
        message,
        code=code,
        status_code=status_code,
        retryable=retryable,
        request_id=request_id,
        hint=hint,
        details=details,
    )
