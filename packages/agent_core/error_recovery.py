"""Error recovery policies for tool, LLM, and sandbox failures (max 3 retries/step).

Callers: Agent loop, step_runner, tool_dispatcher, and unit tests.
Constraints: Max 3 retries per step; recreates missing sandbox and restores snapshot.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Any, Final, Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field

from packages.agent_core.state import AgentRuntimeState
from packages.contracts.common import SandboxId
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.tool import ToolResult
from packages.llm import errors as _le

MAX_STEP_RETRIES: Final[int] = 3
_NON_RETRYABLE_CODES: Final[frozenset[str]] = frozenset(
    "TOOL_POLICY_DENIED AUTH_UNAUTHORIZED AUTH_FORBIDDEN "
    "QUOTA_EXCEEDED SSRF_BLOCKED PATH_TRAVERSAL APPROVAL_DENIED".split()
)
_SANDBOX_CODES: Final[frozenset[str]] = frozenset(
    "SANDBOX_UNAVAILABLE SANDBOX_TIMEOUT SANDBOX_MISSING "
    "SANDBOX_GONE CONTAINER_NOT_FOUND".split()
)
_MISSING_TERMS: Final[tuple[str, ...]] = tuple(
    "not found,missing,gone,unavailable,no such container,dead".split(",")
)


class ErrorSource(StrEnum):
    """Subsystem where a runtime failure originated."""

    tool = "tool"
    llm = "llm"
    sandbox = "sandbox"


class RecoveryStrategy(StrEnum):
    """Recovery action selected for the encountered error."""

    retry_with_guidance = "retry_with_guidance"
    recreate_sandbox = "recreate_sandbox"
    compact_context = "compact_context"
    fail_step = "fail_step"
    abort_task = "abort_task"


class RecoveryDecision(BaseModel):
    """Structured recovery prescription including retry eligibility and LLM feedback."""

    model_config = ConfigDict(frozen=True)

    source: ErrorSource
    strategy: RecoveryStrategy
    retryable: bool
    attempt: int = Field(ge=1)
    max_retries: int = Field(default=MAX_STEP_RETRIES, ge=1)
    backoff_seconds: float = Field(default=0.0, ge=0.0)
    error_code: str
    llm_guidance: str
    sandbox_recreated: bool = False
    snapshot_restored: bool = False
    new_sandbox_id: str | None = None

    @property
    def should_retry(self) -> bool:
        return self.retryable


@runtime_checkable
class SandboxRecreatePort(Protocol):
    """Structural port for creating or replacing a missing task sandbox."""

    async def recreate_for_task(self, task_id: str) -> Any: ...


@runtime_checkable
class WorkspaceSnapshotPort(Protocol):
    """Structural port for restoring a task workspace snapshot into a sandbox."""

    async def restore_latest(self, task_id: str, sandbox_id: str) -> bool: ...


def _extract_sandbox_id(created: Any) -> str:
    if isinstance(created, str):
        return created
    for attr in ("sandbox_id", "id"):
        if val := getattr(created, attr, None):
            return str(val)
    if isinstance(created, dict):
        return str(created.get("sandbox_id") or created.get("id") or "sbx-recovered")
    return "sbx-recovered"


def classify_error_source(
    error: BaseException | ToolResult | AppError | str,
    *,
    explicit_source: ErrorSource | None = None,
) -> tuple[ErrorSource, str, str, bool]:
    """Return (ErrorSource, error_code, message, is_missing_sandbox)."""
    if isinstance(error, _le.LLMError):
        return ErrorSource.llm, str(error.code.value), str(error), False
    code = ""
    if isinstance(error, ToolResult):
        err = error.error
        code = str(err.code.value) if err is not None else "TOOL_EXEC_FAILED"
        out_str = error.output if isinstance(error.output, str) else str(error.output)
        msg = str(err.message if err is not None else (out_str or "Tool failed"))
    elif isinstance(error, AppError):
        code, msg = str(error.code.value), str(error)
    else:
        msg = str(error)

    low = f"{code} {msg}".lower()
    has_term = "sandbox" in low or "container" in low
    is_sbx = (
        explicit_source == ErrorSource.sandbox or code in _SANDBOX_CODES or has_term
    )
    is_missing = is_sbx and (
        code == ErrorCode.SANDBOX_UNAVAILABLE.value
        or any(k in low for k in _MISSING_TERMS)
    )
    if not code:
        if is_missing:
            code = ErrorCode.SANDBOX_UNAVAILABLE.value
        else:
            code = ErrorCode.SANDBOX_TIMEOUT.value if is_sbx else "TOOL_EXEC_FAILED"
    src = explicit_source or (ErrorSource.sandbox if is_sbx else ErrorSource.tool)
    return src, code, msg, bool(is_missing)


class ErrorRecoveryManager:
    """Enforces per-step 3-retry limits, builds LLM feedback, and recovers sandboxes."""

    def __init__(
        self,
        *,
        max_retries: int = MAX_STEP_RETRIES,
        sandbox_port: SandboxRecreatePort | None = None,
        snapshot_port: WorkspaceSnapshotPort | None = None,
    ) -> None:
        if max_retries < 1:
            raise ValueError("max_retries must be >= 1")
        self._max_retries = max_retries
        self._sandbox_port, self._snapshot_port = sandbox_port, snapshot_port
        self._step_attempts: dict[str, int] = {}

    def attempts_for(self, step_key: str) -> int:
        """Return number of recovery attempts recorded for step_key."""
        return self._step_attempts.get(step_key, 0)

    def reset_step(self, step_key: str) -> None:
        """Clear recorded retry count for step_key after success."""
        self._step_attempts.pop(step_key, None)

    async def handle_error(
        self,
        error: BaseException | ToolResult | AppError | str,
        *,
        step_key: str = "default",
        task_id: str | None = None,
        state: AgentRuntimeState | None = None,
        source: ErrorSource | None = None,
    ) -> RecoveryDecision:
        """Evaluate error, run sandbox recovery if needed, and return decision."""
        att = self._step_attempts.get(step_key, 0) + 1
        self._step_attempts[step_key] = att
        tid = task_id or (str(state.task_id) if state is not None else "task-unknown")
        mx, llm, st = self._max_retries, ErrorSource.llm, RecoveryStrategy

        def mk(
            src: ErrorSource,
            strat: RecoveryStrategy,
            retry: bool,
            code: str,
            guide: str,
            wait: float = 0.0,
            **kw: Any,
        ) -> RecoveryDecision:
            d: dict[str, Any] = {"source": src, "strategy": strat, "retryable": retry}
            d.update(attempt=att, max_retries=mx, backoff_seconds=wait)
            d.update(error_code=code, llm_guidance=guide, **kw)
            return RecoveryDecision.model_validate(d)

        if isinstance(error, _le.LLMContextTooLongError):
            g = "Context window exceeded; compacting history before retry."
            return mk(llm, st.compact_context, att <= mx, error.code.value, g)
        if isinstance(error, _le.LLMAuthError | _le.LLMBadRequestError):
            g = f"Non-retryable LLM error ({error.code.value}): {error}"
            return mk(llm, st.abort_task, False, error.code.value, g)

        err_src, code, msg, is_missing = classify_error_source(
            error, explicit_source=source
        )
        if code in _NON_RETRYABLE_CODES:
            q_val = ErrorCode.QUOTA_EXCEEDED.value
            act = st.abort_task if code == q_val else st.fail_step
            g = f"Blocked by policy ({code}): {msg}. Do not bypass security."
            return mk(err_src, act, False, code, g)

        if att > mx:
            g = (
                f"Retry limit ({mx}/{mx}) on {code}: {msg}. "
                "Switch strategy or call ask_user."
            )
            return mk(err_src, st.fail_step, False, code, g)

        if err_src == ErrorSource.sandbox and is_missing:
            rec, rest, nid = await self._recover_missing_sandbox(tid, state=state)
            g = (
                f"Sandbox recreated (id={nid}, snapshot_restored={rest}). "
                "Re-verify process state."
            )
            kw: dict[str, Any] = {"sandbox_recreated": rec, "snapshot_restored": rest}
            kw["new_sandbox_id"] = nid
            wait = min(4.0, 0.5 * att)
            return mk(err_src, st.recreate_sandbox, True, code, g, wait, **kw)

        wait = min(8.0, float(2 ** (att - 1))) if err_src == llm else 0.5
        g = f"[{err_src.value.upper()} {code} ({att}/{mx})]: {msg}. Modify args."
        return mk(err_src, st.retry_with_guidance, True, code, g, wait)

    async def _recover_missing_sandbox(
        self, task_id: str, *, state: AgentRuntimeState | None = None
    ) -> tuple[bool, bool, str | None]:
        if self._sandbox_port is None:
            return False, False, None
        created = await self._sandbox_port.recreate_for_task(task_id)
        new_id = _extract_sandbox_id(created)
        if state is not None and state.task is not None:
            state.task = state.task.model_copy(update={"sandbox_id": SandboxId(new_id)})
        sp = self._snapshot_port
        restored = bool(await sp.restore_latest(task_id, new_id)) if sp else False
        return True, restored, new_id


__all__ = (
    "ErrorRecoveryManager ErrorSource MAX_STEP_RETRIES RecoveryDecision "
    "RecoveryStrategy SandboxRecreatePort WorkspaceSnapshotPort classify_error_source"
).split()
