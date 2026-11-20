"""Unit tests for packages/agent_core/reflector.py.

Covers: Periodic cadence reflection, single-error retry guidance, and mandatory
strategy switch + blocking active todo item after 3 consecutive errors.
"""

from __future__ import annotations

from packages.agent_core.reflector import (
    MAX_CONSECUTIVE_ERRORS,
    ReflectionAction,
    Reflector,
)
from packages.agent_core.state import AgentRuntimeState
from packages.contracts.common import TaskId, UserId, utc_now
from packages.contracts.plan import Plan, TodoItem, TodoStatus
from packages.contracts.task import Task, TaskMode


def _make_state(mode: TaskMode = TaskMode.fast) -> AgentRuntimeState:
    task = Task(
        id=TaskId("01J8Z6K8M7P4R2T9W6X1Y3Z5E1"),
        user_id=UserId("01J8Z6K8M7P4R2T9W6X1Y3Z5E2"),
        title="Reflector Task",
        prompt="ทดสอบการทบทวนหลังเกิดข้อผิดพลาด",
        mode=mode,
        created_at=utc_now(),
    )
    state = AgentRuntimeState.from_task(task)
    state.plan = Plan(
        items=[
            TodoItem(id="step-1", text="ดึงข้อมูลจาก API", status=TodoStatus.in_progress),
            TodoItem(id="step-2", text="สรุปผล", status=TodoStatus.pending),
        ]
    )
    return state


def test_single_and_double_errors_advise_parameter_change() -> None:
    """1 or 2 errors trigger reflection without forcing a strategy switch."""
    state = _make_state()
    reflector = Reflector()

    d1 = reflector.reflect(
        state,
        step_seq=1,
        tool="web_fetch",
        args={"url": "https://example.com/a"},
        ok=False,
        error_code="TOOL_TIMEOUT",
        error_message="Request timed out",
    )
    assert d1.should_reflect is True
    assert d1.consecutive_errors == 1
    assert d1.force_strategy_switch is False
    assert d1.action == ReflectionAction.retry_different_approach
    assert state.plan.items[0].status == TodoStatus.in_progress

    ok_d = reflector.reflect(
        state,
        step_seq=2,
        tool="web_fetch",
        args={"url": "https://example.com/b"},
        ok=True,
    )
    assert ok_d.consecutive_errors == 0
    assert ok_d.should_reflect is False


def test_three_consecutive_errors_force_strategy_switch_and_block_todo() -> None:
    """3 consecutive tool errors force strategy switch and mark active todo blocked."""
    state = _make_state()
    reflector = Reflector()

    for seq in range(1, MAX_CONSECUTIVE_ERRORS):
        decision = reflector.reflect(
            state,
            step_seq=seq,
            tool="shell_exec",
            args={"command": f"curl https://bad.host/{seq}"},
            ok=False,
            error_code="TOOL_EXEC_FAILED",
            error_message="Connection refused",
        )
        assert decision.force_strategy_switch is False

    third = reflector.reflect(
        state,
        step_seq=3,
        tool="shell_exec",
        args={"command": "curl https://bad.host/3"},
        ok=False,
        error_code="TOOL_EXEC_FAILED",
        error_message="Connection refused",
    )
    assert third.should_reflect is True
    assert third.consecutive_errors == 3
    assert third.force_strategy_switch is True
    assert third.block_active_todo is True
    assert third.action == ReflectionAction.switch_strategy
    assert state.plan.items[0].status == TodoStatus.blocked
    assert len(third.forbidden_call_signatures) == 3
    assert "shell_exec" in third.guidance_message


def test_periodic_cadence_reflection_on_success() -> None:
    """Mode cadence (every 5 steps in deep mode, 8 in fast mode) triggers reflection."""
    state = _make_state(mode=TaskMode.deep)
    reflector = Reflector()

    step4 = reflector.reflect(state, step_seq=4, tool="file_read", ok=True)
    assert step4.should_reflect is False

    step5 = reflector.reflect(state, step_seq=5, tool="file_read", ok=True)
    assert step5.should_reflect is True
    assert step5.action == ReflectionAction.continue_execution
    assert step5.force_strategy_switch is False
