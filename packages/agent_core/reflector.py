"""Post-failure and periodic reflection engine enforcing strategy switches on errors.
Callers: Agent loop, step_runner, error_recovery, and unit tests.
Constraints: Uses prompts/reflector.md; forces strategy switch on 3 consecutive errors.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from enum import StrEnum
from typing import Any, Final

from pydantic import BaseModel, ConfigDict, Field

from packages.agent_core.language import DEFAULT_LANGUAGE, resolve_response_language
from packages.agent_core.modes import get_mode_policy
from packages.agent_core.prompt_builder import PromptBuilder
from packages.agent_core.state import AgentRuntimeState
from packages.contracts.llm import LLMMessage, LLMRole, TextBlock
from packages.contracts.plan import Plan, TodoStatus
from packages.contracts.task import TaskMode

MAX_CONSECUTIVE_ERRORS: Final[int] = 3


class ReflectionAction(StrEnum):
    """Action prescribed by the reflector after evaluating step outcomes."""

    continue_execution = "continue"
    retry_different_approach = "retry_different"
    switch_strategy = "switch_strategy"
    ask_user = "ask_user"
    finish_with_limitations = "finish_with_limitations"


class FailureRecord(BaseModel):
    """Captured failure context for a single unsuccessful tool step."""

    model_config = ConfigDict(frozen=True)

    step_seq: int
    tool: str
    args_signature: str
    error_code: str = "TOOL_ERROR"
    error_message: str = ""


class ReflectionDecision(BaseModel):
    """Structured outcome produced by Reflector.reflect()."""

    model_config = ConfigDict(frozen=True)

    should_reflect: bool
    action: ReflectionAction
    consecutive_errors: int = Field(ge=0)
    force_strategy_switch: bool = False
    block_active_todo: bool = False
    forbidden_call_signatures: tuple[str, ...] = ()
    guidance_message: str = ""
    updated_plan: Plan | None = None

    def to_message(self) -> LLMMessage:
        """Convert reflection guidance into a user-role observation message for LLM."""
        blk = TextBlock(text=self.guidance_message)
        return LLMMessage(role=LLMRole.user, content=[blk])


def _dec(
    should: bool,
    act: ReflectionAction,
    errs: int,
    msg: str = "",
    switch: bool = False,
    sigs: tuple[str, ...] = (),
    plan: Plan | None = None,
) -> ReflectionDecision:
    return ReflectionDecision(
        should_reflect=should,
        action=act,
        consecutive_errors=errs,
        force_strategy_switch=switch,
        block_active_todo=switch,
        forbidden_call_signatures=sigs,
        guidance_message=msg,
        updated_plan=plan,
    )


def _canonical_sig(tool: str, args: Mapping[str, object] | None = None) -> str:
    return f"{tool}:{json.dumps(dict(args or {}), sort_keys=True, default=str)}"


def _mark_active_todo_blocked(plan: Plan) -> Plan:
    upd, act = {"status": TodoStatus.blocked}, TodoStatus.in_progress
    items = [
        i.model_copy(update=upd if i.status == act else None, deep=True)
        for i in plan.items
    ]
    return Plan(items=items) if plan.items else plan


def _format_guidance(
    guide: str,
    lang: str,
    streak: int,
    switch: bool,
    last: FailureRecord | None,
    bans: tuple[str, ...],
) -> str:
    err = f"{last.error_code}: {last.error_message}" if last else ""
    desc = f"{last.tool} ({err})" if last else "tool error"
    cap = MAX_CONSECUTIVE_ERRORS
    if switch:
        ban = ", ".join(bans) or "none"
        hdr = (
            f"[MANDATORY STRATEGY SWITCH: {streak} errors] Last: {desc} | "
            f"Forbidden: {ban}\nChange strategy immediately, mark todo "
            "blocked, or call ask_user."
            if lang == "en"
            else f"[บังคับเปลี่ยนกลยุทธ์ทันที: ผิดพลาด {streak} ครั้ง] "
            f"ล่าสุด: {desc} | ห้ามเรียกซ้ำ: {ban}\n"
            "ต้องเปลี่ยนวิธีทันที ตั้ง todo เป็น blocked หรือเรียก ask_user"
        )
    else:
        hdr = (
            f"[Tool Failure Reflection ({streak}/{cap})]: {desc}\n"
            "Do NOT repeat identical tool and arguments; "
            "adjust parameters or tool."
            if lang == "en"
            else f"[ทบทวนความล้มเหลว Tool ({streak}/{cap})]: {desc}\n"
            "ห้ามเรียก tool และ arguments เดิมซ้ำ "
            "ให้ปรับพารามิเตอร์หรือเปลี่ยนวิธี"
        )
    return f"{hdr}\n\n{guide}"


class Reflector:
    """Tracks consecutive tool failures and generates root-cause reflection guidance."""

    def __init__(
        self,
        *,
        prompt_builder: PromptBuilder | None = None,
        max_consecutive_errors: int = MAX_CONSECUTIVE_ERRORS,
    ) -> None:
        if max_consecutive_errors < 1:
            raise ValueError("max_consecutive_errors must be >= 1")
        self._prompt_builder = prompt_builder or PromptBuilder()
        self._max_errors = max_consecutive_errors
        self._consecutive_errors = 0
        self._failures: list[FailureRecord] = []

    @property
    def consecutive_errors(self) -> int:
        return self._consecutive_errors

    @property
    def failures(self) -> tuple[FailureRecord, ...]:
        return tuple(self._failures)

    def reset_errors(self) -> None:
        """Reset consecutive error count after a successful step."""
        self._consecutive_errors = 0

    def record_outcome(
        self,
        step_seq: int,
        tool: str,
        ok: bool,
        args: Mapping[str, object] | None = None,
        error_code: str = "TOOL_ERROR",
        error_message: str = "",
    ) -> int:
        """Record step success/failure and return current consecutive error count."""
        if ok:
            self._consecutive_errors = 0
            return 0
        self._consecutive_errors += 1
        sig, ec = _canonical_sig(tool, args), error_code or "TOOL_ERROR"
        d: dict[str, Any] = {"step_seq": step_seq, "tool": tool, "args_signature": sig}
        d.update(error_code=ec, error_message=error_message)
        self._failures.append(FailureRecord.model_validate(d))
        return self._consecutive_errors

    def should_reflect(
        self,
        step_seq: int,
        *,
        mode: TaskMode | str = TaskMode.fast,
        had_error: bool = False,
    ) -> bool:
        """Return True if reflection should run after step_seq."""
        if self._consecutive_errors >= self._max_errors:
            return True
        return get_mode_policy(mode).should_reflect(step_seq, had_error=had_error)

    def reflect(
        self,
        state: AgentRuntimeState,
        *,
        step_seq: int | None = None,
        tool: str | None = None,
        args: Mapping[str, object] | None = None,
        ok: bool | None = None,
        error_code: str = "TOOL_ERROR",
        error_message: str = "",
    ) -> ReflectionDecision:
        """Evaluate step result or error streak and return ReflectionDecision."""
        seq = step_seq if step_seq is not None else state.step_seq
        if ok is not None and tool is not None:
            self.record_outcome(seq, tool, ok, args, error_code, error_message)
        had_error = (ok is False) or (self._consecutive_errors > 0)
        cnt, ra = self._consecutive_errors, ReflectionAction
        if not self.should_reflect(seq, mode=state.mode, had_error=had_error):
            return _dec(False, ra.continue_execution, cnt)

        guide = self._prompt_builder.build_reflector()
        lang = resolve_response_language(state, default=DEFAULT_LANGUAGE)
        sigs = tuple(dict.fromkeys(f.args_signature for f in self._failures[-5:]))
        last_fail = self._failures[-1] if self._failures else None

        if cnt >= self._max_errors:
            b_plan = _mark_active_todo_blocked(state.plan)
            state.plan = b_plan
            q = error_code in {"QUOTA_EXCEEDED", "BUDGET_EXCEEDED"}
            act = ra.finish_with_limitations if q else ra.switch_strategy
            msg = _format_guidance(guide, lang, cnt, True, last_fail, sigs)
            return _dec(True, act, cnt, msg, True, sigs, b_plan)

        if had_error:
            msg = _format_guidance(guide, lang, cnt, False, last_fail, sigs)
            return _dec(True, ra.retry_different_approach, cnt, msg, sigs=sigs)

        en_p = f"[Reflection Step {seq}] Check todo.md and remaining budget."
        th_p = f"[ทบทวนความคืบหน้า ขั้นที่ {seq}] ตรวจสถานะ todo.md และงบที่เหลือ"
        return _dec(
            True, ra.continue_execution, 0, f"{en_p if lang == 'en' else th_p}\n{guide}"
        )


__all__ = (
    "FailureRecord MAX_CONSECUTIVE_ERRORS ReflectionAction ReflectionDecision Reflector"
).split()
