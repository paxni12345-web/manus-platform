"""Initial task planner and skip-planning heuristic for simple vs complex tasks.
Callers: Agent loop initialization, replan flows, and unit tests.
Constraints: Skips simple 1-step queries in fast mode; caps steps & <=1 in_progress.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from typing import Any, Final, Protocol, runtime_checkable

from packages.agent_core import plan_store as _ps
from packages.agent_core.language import DEFAULT_LANGUAGE, resolve_response_language
from packages.agent_core.modes import get_mode_policy
from packages.agent_core.prompt_builder import PromptBuilder
from packages.agent_core.state import AgentRuntimeState
from packages.config.model_catalog import ModelRole
from packages.contracts import llm as _llm
from packages.contracts.plan import Plan, TodoItem, TodoStatus
from packages.contracts.task import TaskMode

_COMPLEX_KEYWORDS_RE: Final[re.Pattern[str]] = re.compile(
    r"(?:สร้าง|เขียนโค้ด|เขียนไฟล์|ค้นหาและ|วิเคราะห์|เปรียบเทียบ|รายงาน|วิจัย|ทดสอบ|แก้ไขไฟล์|รันทดสอบ"
    r"|พัฒนา|ออกแบบและ|สรุปจากหลาย|สไลด์|เว็บไซต์|แดชบอร์ด"
    r"|\b(?:implement|build|create|develop|refactor|research|compare|analyze|generate|deploy"
    r"|scrape|benchmark|investigate|write\s+a\s+report|step\s+by\s+step|todo\.md|pytest)\b)",
    re.IGNORECASE,
)
_NUMBERED_STEPS_RE: Final[re.Pattern[str]] = re.compile(
    r"(?:^|\n)\s*(?:1[.)]|-\s+\S+).*(?:\n\s*(?:2[.)]|-\s+\S+))", re.DOTALL
)
_JSON_FENCE_RE: Final[re.Pattern[str]] = re.compile(
    r"```(?:json)?\s*([\s\S]*?)```", re.IGNORECASE
)
_BULLET_LINE_RE: Final[re.Pattern[str]] = re.compile(
    r"^\s*(?:[-*•]|\d+[.)])\s+(.+?)\s*$"
)
_VALID_STATUSES: Final[frozenset[str]] = frozenset(s.value for s in TodoStatus)


@runtime_checkable
class PlannerLLMPort(Protocol):
    """Structural LLM client port used by Planner."""

    async def chat(
        self, request: _llm.LLMRequest, **kwargs: Any
    ) -> _llm.LLMResponse: ...


def should_skip_planning(
    prompt: str | None, *, mode: TaskMode | str = TaskMode.fast
) -> bool:
    """Return True when a task is a direct single-step query that needs no plan."""
    policy = get_mode_policy(TaskMode(str(mode)))
    text = (prompt or "").strip()
    if not text:
        return True
    if policy.require_initial_plan:
        return False
    if _NUMBERED_STEPS_RE.search(text) or _COMPLEX_KEYWORDS_RE.search(text):
        return False
    return len(text) <= 140 and len(text.split()) <= 24 and text.count("\n") <= 1


def _normalize_items(
    raw_items: Sequence[Any], max_steps: int, start_first_item: bool
) -> Plan:
    limit = max(1, min(max_steps, _ps.DEFAULT_MAX_PLAN_STEPS))
    items: list[TodoItem] = []
    has_active = False
    for idx, entry in enumerate(list(raw_items)[:limit], start=1):
        if isinstance(entry, TodoItem):
            iid, text, st = entry.id, entry.text, entry.status
        elif isinstance(entry, Mapping):
            iid = str(entry.get("id") or f"step-{idx}")
            text = str(entry.get("text") or entry.get("title") or "").strip()
            raw_st = str(entry.get("status") or "pending").lower()
            st = TodoStatus(raw_st) if raw_st in _VALID_STATUSES else TodoStatus.pending
        else:
            iid, text, st = f"step-{idx}", str(entry).strip(), TodoStatus.pending
        if not text:
            continue
        if st == TodoStatus.in_progress:
            st = TodoStatus.pending if has_active else TodoStatus.in_progress
            has_active = True
        items.append(TodoItem(id=iid or f"step-{len(items) + 1}", text=text, status=st))

    if items and start_first_item and not has_active:
        if all(i.status == TodoStatus.pending for i in items):
            items[0] = items[0].model_copy(update={"status": TodoStatus.in_progress})
    return _ps.validate_plan(items, max_steps=limit)


def parse_plan_output(
    raw: str | Sequence[Any],
    *,
    max_steps: int = _ps.DEFAULT_MAX_PLAN_STEPS,
    start_first_item: bool = True,
) -> Plan:
    """Parse LLM JSON, markdown todo list, or bullet lines into a validated Plan."""

    def norm(seq: Sequence[Any]) -> Plan:
        return _normalize_items(seq, max_steps, start_first_item)

    if not isinstance(raw, str):
        return norm(list(raw))
    text = raw.strip()
    if not text:
        return Plan()

    for cand in [m.group(1).strip() for m in _JSON_FENCE_RE.finditer(text)] + [text]:
        if not (cand.startswith("{") or cand.startswith("[")):
            continue
        try:
            loaded = json.loads(cand)
            seq = loaded.get("items") if isinstance(loaded, Mapping) else loaded
            if isinstance(seq, list):
                return norm(seq)
        except (json.JSONDecodeError, TypeError, ValueError):
            continue

    if (todo_parsed := _ps.parse_todo_markdown(text)).items:
        return norm(todo_parsed.items)
    bullets = [
        m.group(1).strip()
        for line in text.splitlines()
        if (m := _BULLET_LINE_RE.match(line)) and not line.strip().startswith("#")
    ]
    return norm(bullets)


def build_default_plan(
    prompt: str,
    *,
    language: str = DEFAULT_LANGUAGE,
    max_steps: int = _ps.DEFAULT_MAX_PLAN_STEPS,
) -> Plan:
    """Build a concise verifiable fallback plan in the user's target language."""
    goal = " ".join(prompt.strip().split())[:80] or "งานที่ได้รับมอบหมาย"
    en_steps = (
        f"Analyze requirements and workspace context for: {goal}",
        "Execute core implementation or research steps and record findings",
        "Verify deliverables and quality checks before calling finish",
    )
    th_steps = (
        f"วิเคราะห์ความต้องการและสำรวจบริบทสำหรับ: {goal}",
        "ดำเนินการตามขั้นตอนหลักและบันทึกผลลัพธ์ลงใน workspace",
        "ตรวจสอบความถูกต้องของผลลัพธ์และไฟล์ส่งมอบก่อนเรียก finish",
    )
    steps = en_steps if language == "en" else th_steps
    return _normalize_items(steps, max_steps=max_steps, start_first_item=True)


def resolve_user_goal(state: AgentRuntimeState) -> str:
    """Extract the primary user goal text from runtime state messages."""
    for m in state.messages:
        if m.role == _llm.LLMRole.user:
            for b in m.content:
                if isinstance(b, _llm.TextBlock) and b.text.strip():
                    return b.text.strip()
    return ""


class Planner:
    """Generates and validates initial or updated task execution plans."""

    def __init__(
        self,
        *,
        llm_client: Any = None,
        plan_store: _ps.PlanStore | None = None,
        prompt_builder: PromptBuilder | None = None,
    ) -> None:
        self._llm, self._plan_store = llm_client, plan_store
        self._prompt_builder = prompt_builder or PromptBuilder()

    async def create_plan(
        self,
        state: AgentRuntimeState,
        *,
        prompt: str | None = None,
        force: bool = False,
        max_steps: int | None = None,
    ) -> Plan:
        """Create a verifiable Plan (or empty Plan if skipped) and sync state/store."""
        fallback = (state.task.prompt if state.task else "") or resolve_user_goal(state)
        user_goal = prompt or fallback
        policy = get_mode_policy(state.mode)
        cap = min(max_steps or policy.max_plan_steps, _ps.DEFAULT_MAX_PLAN_STEPS)
        if not force and should_skip_planning(user_goal, mode=state.mode):
            return Plan()

        lang = resolve_response_language(state, default=DEFAULT_LANGUAGE)
        plan, pb = Plan(), self._prompt_builder
        if self._llm is not None:
            guide = pb.build_planner()
            instr = f"{guide}\n\nLang: {lang}\nMax steps: {cap}\nTask: {user_goal}"
            sys_t = pb.build_system(
                mode=state.mode, response_language=lang, state=state
            )
            tb, mt = _llm.TextBlock, 1024
            mdl = policy.model_for_role(ModelRole.planner)
            msg = _llm.LLMMessage(role=_llm.LLMRole.user, content=[tb(text=instr)])
            req = _llm.LLMRequest(
                model=mdl, system=sys_t, messages=[msg], max_tokens=mt
            )
            resp = await self._fetch_llm(req, state)
            out = "\n".join(b.text for b in resp.content if isinstance(b, tb))
            plan = parse_plan_output(out, max_steps=cap, start_first_item=True)

        if not plan.items:
            plan = build_default_plan(user_goal, language=lang, max_steps=cap)
        if self._plan_store is not None:
            return await self._plan_store.save(state.task_id, plan, state=state)
        state.plan = plan.model_copy(deep=True)
        return plan

    async def _fetch_llm(
        self, request: _llm.LLMRequest, state: AgentRuntimeState
    ) -> _llm.LLMResponse:
        if self._llm is None:
            raise RuntimeError("Planner requires llm_client")
        chat_fn = getattr(self._llm, "chat", None)
        if callable(chat_fn):
            try:
                kw: dict[str, Any] = {"role": ModelRole.planner, "mode": state.mode}
                kw["task_id"] = str(state.task_id)
                res = await chat_fn(request, **kw)
            except TypeError:
                res = await chat_fn(request)
            return _llm.LLMResponse.model_validate(res)
        raw = await self._llm.complete(request=request, model=request.model)
        if isinstance(raw, _llm.LLMResponse):
            return raw
        text = str(raw.get("content", "")) if isinstance(raw, Mapping) else str(raw)
        end, u, m = _llm.StopReason.end_turn, _llm.Usage(), request.model
        blk: list[_llm.ContentBlock] = [_llm.TextBlock(text=text)]
        return _llm.LLMResponse(content=blk, stop_reason=end, usage=u, model=m)


__all__ = (
    "Planner PlannerLLMPort build_default_plan parse_plan_output "
    "resolve_user_goal should_skip_planning"
).split()
