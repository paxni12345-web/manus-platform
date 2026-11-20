"""Unit tests for packages/agent_core/error_recovery.py.

Covers: Missing sandbox recreation + workspace snapshot restoration, per-step 3-retry
cap, LLM context compaction recovery, and non-retryable security policy errors.
"""

from __future__ import annotations

from packages.agent_core.error_recovery import (
    ErrorRecoveryManager,
    ErrorSource,
    RecoveryStrategy,
)
from packages.agent_core.state import AgentRuntimeState
from packages.contracts.common import SandboxId, TaskId, UserId, utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.task import Task
from packages.contracts.tool import ToolError, ToolResult
from packages.llm.errors import LLMContextTooLongError, LLMRateLimitedError


class _FakeSandboxRecovery:
    def __init__(self) -> None:
        self.recreated_tasks: list[str] = []

    async def recreate_for_task(self, task_id: str) -> dict[str, str]:
        self.recreated_tasks.append(task_id)
        return {"sandbox_id": f"sbx-new-{len(self.recreated_tasks)}"}


class _FakeSnapshotRestore:
    def __init__(self) -> None:
        self.restored: list[tuple[str, str]] = []

    async def restore_latest(self, task_id: str, sandbox_id: str) -> bool:
        self.restored.append((task_id, sandbox_id))
        return True


def _make_state() -> AgentRuntimeState:
    task = Task(
        id=TaskId("01J8Z6K8M7P4R2T9W6X1Y3Z5F1"),
        user_id=UserId("01J8Z6K8M7P4R2T9W6X1Y3Z5F2"),
        title="Sandbox Recovery",
        prompt="รันโค้ดวิเคราะห์ข้อมูล",
        sandbox_id=SandboxId("sbx-old-1"),
        created_at=utc_now(),
    )
    return AgentRuntimeState.from_task(task)


async def test_missing_sandbox_recreates_and_restores_snapshot() -> None:
    """When sandbox disappears, ErrorRecoveryManager recreates and restores it."""
    state = _make_state()
    sbx_port = _FakeSandboxRecovery()
    snap_port = _FakeSnapshotRestore()
    mgr = ErrorRecoveryManager(sandbox_port=sbx_port, snapshot_port=snap_port)

    missing_err = AppError(
        ErrorCode.SANDBOX_UNAVAILABLE, "Container sbx-old-1 not found"
    )
    decision = await mgr.handle_error(missing_err, step_key="step-1", state=state)

    assert decision.source == ErrorSource.sandbox
    assert decision.strategy == RecoveryStrategy.recreate_sandbox
    assert decision.retryable is True
    assert decision.sandbox_recreated is True
    assert decision.snapshot_restored is True
    assert decision.new_sandbox_id == "sbx-new-1"
    assert sbx_port.recreated_tasks == [str(state.task_id)]
    assert snap_port.restored == [(str(state.task_id), "sbx-new-1")]
    assert state.task is not None and state.task.sandbox_id == "sbx-new-1"


async def test_step_retry_limit_caps_at_three_attempts() -> None:
    """Transient tool/LLM failures are retryable up to 3 times, then fail_step."""
    mgr = ErrorRecoveryManager(max_retries=3)
    tool_fail = ToolResult(
        ok=False,
        output="",
        error=ToolError(
            code=ErrorCode.TOOL_TIMEOUT, message="Command timed out", retryable=True
        ),
    )

    for expected_attempt in (1, 2, 3):
        d = await mgr.handle_error(tool_fail, step_key="step-timeout")
        assert d.attempt == expected_attempt
        assert d.retryable is True
        assert d.strategy == RecoveryStrategy.retry_with_guidance

    fourth = await mgr.handle_error(tool_fail, step_key="step-timeout")
    assert fourth.attempt == 4
    assert fourth.retryable is False
    assert fourth.strategy == RecoveryStrategy.fail_step


async def test_llm_context_too_long_and_policy_denied_handling() -> None:
    """Context-too-long triggers compaction; policy denied fails without retry."""
    mgr = ErrorRecoveryManager()

    ctx_decision = await mgr.handle_error(
        LLMContextTooLongError("Prompt exceeds context window"), step_key="llm-1"
    )
    assert ctx_decision.source == ErrorSource.llm
    assert ctx_decision.strategy == RecoveryStrategy.compact_context
    assert ctx_decision.retryable is True

    rate_decision = await mgr.handle_error(
        LLMRateLimitedError("429 Too Many Requests"), step_key="llm-rate"
    )
    assert rate_decision.retryable is True
    assert rate_decision.backoff_seconds >= 1.0

    policy_err = AppError(
        ErrorCode.TOOL_POLICY_DENIED, "SSRF blocked to 169.254.169.254"
    )
    denied_decision = await mgr.handle_error(policy_err, step_key="sec-1")
    assert denied_decision.retryable is False
    assert denied_decision.strategy == RecoveryStrategy.fail_step
