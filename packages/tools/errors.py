"""Tool-layer structured exceptions mapped to canonical ErrorCodes and ToolErrors.

Callers: Tool base/registry/executor, security guards, and concrete tool handlers.
Constraints: Imports only packages.contracts; preserves safe retryable/status metadata.
"""

from __future__ import annotations

from packages.contracts.common import ApprovalId, JsonDict
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.tool import RiskLevel, ToolError


class ToolExecutionError(AppError):
    """Base exception raised by tools and mapped cleanly into ToolError payloads."""

    def __init__(
        self,
        code: ErrorCode,
        message: str,
        *,
        hint: str | None = None,
        details: JsonDict | None = None,
        retryable: bool | None = None,
    ) -> None:
        super().__init__(
            code,
            message,
            details=details,
            hint=hint,
            retryable=retryable,
        )

    def to_tool_error(self) -> ToolError:
        """Convert this exception into a serializable contracts ToolError."""
        return ToolError(
            code=self.code,
            message=self.message,
            hint=self.hint,
            retryable=self.retryable,
        )


class ToolArgumentError(ToolExecutionError):
    """Raised when tool invocation arguments fail schema or semantic validation."""

    def __init__(
        self,
        message: str,
        *,
        field: str | None = None,
        hint: str | None = None,
        details: JsonDict | None = None,
        code: ErrorCode = ErrorCode.VALIDATION_ERROR,
    ) -> None:
        merged = dict(details) if details is not None else {}
        if field is not None:
            merged.setdefault("field", field)
        super().__init__(
            code,
            message,
            hint=hint,
            details=merged,
            retryable=False,
        )
        self.field = field


class ToolTimeout(ToolExecutionError):
    """Raised when a tool execution exceeds its configured timeout budget."""

    def __init__(
        self,
        message: str = "Tool execution timed out",
        *,
        tool_name: str | None = None,
        timeout_s: int | float | None = None,
        hint: str | None = None,
        details: JsonDict | None = None,
    ) -> None:
        merged = dict(details) if details is not None else {}
        if tool_name is not None:
            merged.setdefault("tool", tool_name)
        if timeout_s is not None:
            merged.setdefault("timeout_s", timeout_s)
        super().__init__(
            ErrorCode.TOOL_TIMEOUT,
            message,
            hint=hint,
            details=merged,
            retryable=True,
        )
        self.tool_name = tool_name
        self.timeout_s = timeout_s


class SandboxUnavailable(ToolExecutionError):
    """Raised when the task sandbox cannot be provisioned, reached, or resumed."""

    def __init__(
        self,
        message: str = "Sandbox environment is unavailable",
        *,
        sandbox_id: str | None = None,
        hint: str | None = None,
        details: JsonDict | None = None,
        retryable: bool = True,
    ) -> None:
        merged = dict(details) if details is not None else {}
        if sandbox_id is not None:
            merged.setdefault("sandbox_id", sandbox_id)
        super().__init__(
            ErrorCode.SANDBOX_UNAVAILABLE,
            message,
            hint=hint,
            details=merged,
            retryable=retryable,
        )
        self.sandbox_id = sandbox_id


class PolicyDenied(ToolExecutionError):
    """Raised when a security guardrail blocks a command, path, or target URL."""

    def __init__(
        self,
        message: str,
        *,
        policy: str | None = None,
        code: ErrorCode = ErrorCode.TOOL_POLICY_DENIED,
        hint: str | None = None,
        details: JsonDict | None = None,
    ) -> None:
        merged = dict(details) if details is not None else {}
        if policy is not None:
            merged.setdefault("policy", policy)
        super().__init__(
            code,
            message,
            hint=hint,
            details=merged,
            retryable=False,
        )
        self.policy = policy


class NeedsApproval(ToolExecutionError):
    """Raised when a medium- or high-risk tool action requires user approval."""

    def __init__(
        self,
        message: str = "Tool action requires explicit user approval",
        *,
        action: str | None = None,
        risk: RiskLevel = RiskLevel.high,
        approval_id: ApprovalId | None = None,
        hint: str | None = None,
        details: JsonDict | None = None,
    ) -> None:
        merged = dict(details) if details is not None else {}
        if action is not None:
            merged.setdefault("action", action)
        merged.setdefault("risk", risk.value)
        if approval_id is not None:
            merged.setdefault("approval_id", str(approval_id))
        super().__init__(
            ErrorCode.TOOL_NEEDS_APPROVAL,
            message,
            hint=hint,
            details=merged,
            retryable=False,
        )
        self.action = action
        self.risk = risk
        self.approval_id = approval_id


__all__ = [
    "NeedsApproval",
    "PolicyDenied",
    "SandboxUnavailable",
    "ToolArgumentError",
    "ToolExecutionError",
    "ToolTimeout",
]
