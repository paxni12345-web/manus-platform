"""Canonical error taxonomy, HTTP status/retryability mappings, and AppError exception.

Callers: Contracts, config, security, llm, tools, sandbox, agent_core, and API.
Constraints: Every ErrorCode maps to an HTTP status and retryable flag; no traces.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Final

from pydantic import BaseModel, Field

from packages.contracts.common import JsonDict


class ErrorCode(StrEnum):
    """Canonical platform error codes shared across API, worker, tools, and UI."""

    AUTH_UNAUTHORIZED = "AUTH_UNAUTHORIZED"
    AUTH_TOKEN_EXPIRED = "AUTH_TOKEN_EXPIRED"
    AUTH_FORBIDDEN = "AUTH_FORBIDDEN"

    QUOTA_EXCEEDED = "QUOTA_EXCEEDED"
    QUOTA_CONCURRENT_LIMIT = "QUOTA_CONCURRENT_LIMIT"
    RATE_LIMITED = "RATE_LIMITED"

    VALIDATION_ERROR = "VALIDATION_ERROR"
    INVALID_TRANSITION = "INVALID_TRANSITION"
    PATH_TRAVERSAL = "PATH_TRAVERSAL"

    NOT_FOUND_TASK = "NOT_FOUND_TASK"
    NOT_FOUND_FILE = "NOT_FOUND_FILE"

    SANDBOX_UNAVAILABLE = "SANDBOX_UNAVAILABLE"
    SANDBOX_TIMEOUT = "SANDBOX_TIMEOUT"

    LLM_RATE_LIMITED = "LLM_RATE_LIMITED"
    LLM_OVERLOADED = "LLM_OVERLOADED"
    LLM_CONTEXT_TOO_LONG = "LLM_CONTEXT_TOO_LONG"

    TOOL_POLICY_DENIED = "TOOL_POLICY_DENIED"
    TOOL_NEEDS_APPROVAL = "TOOL_NEEDS_APPROVAL"
    TOOL_TIMEOUT = "TOOL_TIMEOUT"

    CONNECTOR_AUTH_REQUIRED = "CONNECTOR_AUTH_REQUIRED"
    CONNECTOR_TOKEN_EXPIRED = "CONNECTOR_TOKEN_EXPIRED"
    CONNECTOR_SCOPE_INSUFFICIENT = "CONNECTOR_SCOPE_INSUFFICIENT"
    CONNECTOR_RATE_LIMITED = "CONNECTOR_RATE_LIMITED"
    CONNECTOR_PROVIDER_DOWN = "CONNECTOR_PROVIDER_DOWN"

    MCP_INVALID_CONFIG = "MCP_INVALID_CONFIG"
    MCP_SERVER_UNREACHABLE = "MCP_SERVER_UNREACHABLE"
    MCP_TOOL_RUG_PULL = "MCP_TOOL_RUG_PULL"

    SKILL_INVALID_MANIFEST = "SKILL_INVALID_MANIFEST"
    SKILL_SIGNATURE_INVALID = "SKILL_SIGNATURE_INVALID"
    SKILL_POLICY_REJECTED = "SKILL_POLICY_REJECTED"

    MEMORY_POLICY_FORBIDDEN = "MEMORY_POLICY_FORBIDDEN"
    MEMORY_NOT_FOUND = "MEMORY_NOT_FOUND"
    MEMORY_LIMIT_EXCEEDED = "MEMORY_LIMIT_EXCEEDED"

    SCHEDULE_INVALID_EXPR = "SCHEDULE_INVALID_EXPR"
    SCHEDULE_QUOTA_EXCEEDED = "SCHEDULE_QUOTA_EXCEEDED"
    TRIGGER_SIGNATURE_INVALID = "TRIGGER_SIGNATURE_INVALID"

    ORG_PERMISSION_DENIED = "ORG_PERMISSION_DENIED"
    ORG_POLICY_CONFLICT = "ORG_POLICY_CONFLICT"
    ORG_INVITATION_INVALID = "ORG_INVITATION_INVALID"

    TAKEOVER_CONFLICT = "TAKEOVER_CONFLICT"
    TAKEOVER_EXPIRED = "TAKEOVER_EXPIRED"
    TAKEOVER_RATE_LIMITED = "TAKEOVER_RATE_LIMITED"

    INTERNAL_ERROR = "INTERNAL_ERROR"


ERROR_HTTP_STATUS: Final[dict[ErrorCode, int]] = {
    ErrorCode.AUTH_UNAUTHORIZED: 401,
    ErrorCode.AUTH_TOKEN_EXPIRED: 401,
    ErrorCode.AUTH_FORBIDDEN: 403,
    ErrorCode.QUOTA_EXCEEDED: 402,
    ErrorCode.QUOTA_CONCURRENT_LIMIT: 429,
    ErrorCode.RATE_LIMITED: 429,
    ErrorCode.VALIDATION_ERROR: 422,
    ErrorCode.INVALID_TRANSITION: 409,
    ErrorCode.PATH_TRAVERSAL: 422,
    ErrorCode.NOT_FOUND_TASK: 404,
    ErrorCode.NOT_FOUND_FILE: 404,
    ErrorCode.SANDBOX_UNAVAILABLE: 503,
    ErrorCode.SANDBOX_TIMEOUT: 504,
    ErrorCode.LLM_RATE_LIMITED: 429,
    ErrorCode.LLM_OVERLOADED: 503,
    ErrorCode.LLM_CONTEXT_TOO_LONG: 422,
    ErrorCode.TOOL_POLICY_DENIED: 403,
    ErrorCode.TOOL_NEEDS_APPROVAL: 409,
    ErrorCode.TOOL_TIMEOUT: 504,
    ErrorCode.CONNECTOR_AUTH_REQUIRED: 401,
    ErrorCode.CONNECTOR_TOKEN_EXPIRED: 401,
    ErrorCode.CONNECTOR_SCOPE_INSUFFICIENT: 403,
    ErrorCode.CONNECTOR_RATE_LIMITED: 429,
    ErrorCode.CONNECTOR_PROVIDER_DOWN: 503,
    ErrorCode.MCP_INVALID_CONFIG: 400,
    ErrorCode.MCP_SERVER_UNREACHABLE: 502,
    ErrorCode.MCP_TOOL_RUG_PULL: 409,
    ErrorCode.SKILL_INVALID_MANIFEST: 400,
    ErrorCode.SKILL_SIGNATURE_INVALID: 403,
    ErrorCode.SKILL_POLICY_REJECTED: 403,
    ErrorCode.MEMORY_POLICY_FORBIDDEN: 400,
    ErrorCode.MEMORY_NOT_FOUND: 404,
    ErrorCode.MEMORY_LIMIT_EXCEEDED: 413,
    ErrorCode.SCHEDULE_INVALID_EXPR: 400,
    ErrorCode.SCHEDULE_QUOTA_EXCEEDED: 429,
    ErrorCode.TRIGGER_SIGNATURE_INVALID: 401,
    ErrorCode.ORG_PERMISSION_DENIED: 403,
    ErrorCode.ORG_POLICY_CONFLICT: 409,
    ErrorCode.ORG_INVITATION_INVALID: 400,
    ErrorCode.TAKEOVER_CONFLICT: 409,
    ErrorCode.TAKEOVER_EXPIRED: 410,
    ErrorCode.TAKEOVER_RATE_LIMITED: 429,
    ErrorCode.INTERNAL_ERROR: 500,
}

ERROR_RETRYABLE: Final[dict[ErrorCode, bool]] = {
    ErrorCode.AUTH_UNAUTHORIZED: False,
    ErrorCode.AUTH_TOKEN_EXPIRED: False,
    ErrorCode.AUTH_FORBIDDEN: False,
    ErrorCode.QUOTA_EXCEEDED: False,
    ErrorCode.QUOTA_CONCURRENT_LIMIT: True,
    ErrorCode.RATE_LIMITED: True,
    ErrorCode.VALIDATION_ERROR: False,
    ErrorCode.INVALID_TRANSITION: False,
    ErrorCode.PATH_TRAVERSAL: False,
    ErrorCode.NOT_FOUND_TASK: False,
    ErrorCode.NOT_FOUND_FILE: False,
    ErrorCode.SANDBOX_UNAVAILABLE: True,
    ErrorCode.SANDBOX_TIMEOUT: True,
    ErrorCode.LLM_RATE_LIMITED: True,
    ErrorCode.LLM_OVERLOADED: True,
    ErrorCode.LLM_CONTEXT_TOO_LONG: False,
    ErrorCode.TOOL_POLICY_DENIED: False,
    ErrorCode.TOOL_NEEDS_APPROVAL: False,
    ErrorCode.TOOL_TIMEOUT: True,
    ErrorCode.CONNECTOR_AUTH_REQUIRED: False,
    ErrorCode.CONNECTOR_TOKEN_EXPIRED: False,
    ErrorCode.CONNECTOR_SCOPE_INSUFFICIENT: False,
    ErrorCode.CONNECTOR_RATE_LIMITED: True,
    ErrorCode.CONNECTOR_PROVIDER_DOWN: True,
    ErrorCode.MCP_INVALID_CONFIG: False,
    ErrorCode.MCP_SERVER_UNREACHABLE: True,
    ErrorCode.MCP_TOOL_RUG_PULL: False,
    ErrorCode.SKILL_INVALID_MANIFEST: False,
    ErrorCode.SKILL_SIGNATURE_INVALID: False,
    ErrorCode.SKILL_POLICY_REJECTED: False,
    ErrorCode.MEMORY_POLICY_FORBIDDEN: False,
    ErrorCode.MEMORY_NOT_FOUND: False,
    ErrorCode.MEMORY_LIMIT_EXCEEDED: False,
    ErrorCode.SCHEDULE_INVALID_EXPR: False,
    ErrorCode.SCHEDULE_QUOTA_EXCEEDED: False,
    ErrorCode.TRIGGER_SIGNATURE_INVALID: False,
    ErrorCode.ORG_PERMISSION_DENIED: False,
    ErrorCode.ORG_POLICY_CONFLICT: True,
    ErrorCode.ORG_INVITATION_INVALID: False,
    ErrorCode.TAKEOVER_CONFLICT: False,
    ErrorCode.TAKEOVER_EXPIRED: False,
    ErrorCode.TAKEOVER_RATE_LIMITED: False,
    ErrorCode.INTERNAL_ERROR: False,
}


def get_http_status(code: ErrorCode) -> int:
    """Return the canonical HTTP status code for an ErrorCode."""
    return ERROR_HTTP_STATUS[code]


def is_retryable_error(code: ErrorCode) -> bool:
    """Return whether operations failing with this ErrorCode are retryable."""
    return ERROR_RETRYABLE[code]


class ErrorDetail(BaseModel):
    """Serializable structured error payload used in events and API responses."""

    code: ErrorCode
    message: str = Field(min_length=1)
    retryable: bool = False
    hint: str | None = None
    details: JsonDict = Field(default_factory=dict)


class AppError(Exception):
    """Base structured exception mapped to HTTP status codes and API error responses."""

    def __init__(
        self,
        code: ErrorCode,
        message: str,
        *,
        details: JsonDict | None = None,
        hint: str | None = None,
        retryable: bool | None = None,
        http_status: int | None = None,
        request_id: str | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.details: JsonDict = dict(details) if details is not None else {}
        self.hint = hint
        self.retryable = ERROR_RETRYABLE[code] if retryable is None else retryable
        self.http_status = (
            ERROR_HTTP_STATUS[code] if http_status is None else http_status
        )
        self.request_id = request_id

    def to_detail(self) -> ErrorDetail:
        """Convert this exception into a safe serializable ErrorDetail model."""
        return ErrorDetail(
            code=self.code,
            message=self.message,
            retryable=self.retryable,
            hint=self.hint,
            details=self.details,
        )


__all__ = [
    "ERROR_HTTP_STATUS",
    "ERROR_RETRYABLE",
    "AppError",
    "ErrorCode",
    "ErrorDetail",
    "get_http_status",
    "is_retryable_error",
]
