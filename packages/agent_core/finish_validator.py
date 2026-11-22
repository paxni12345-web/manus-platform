"""Pre-finish validator checking summary, active todos, and deliverable files.

Callers: FinishTool (FinishPort), agent loop completion guard, and unit tests.
Constraints: Rejects premature finish when active todos remain or files are empty.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from packages.agent_core.deliverables import DeliverablesCollector, FileRepoPort
from packages.agent_core.state import AgentRuntimeState
from packages.contracts.common import TaskId
from packages.contracts.plan import Plan, TodoStatus
from packages.contracts.tool import DeliverableSpec, FinishPort, FinishValidation
from packages.tools.base import SandboxPort


@dataclass(frozen=True, slots=True)
class FinishCheckResult:
    """Detailed validation outcome with actionable LLM remediation feedback."""

    validation: FinishValidation
    incomplete_todo_ids: tuple[str, ...] = ()
    empty_paths: tuple[str, ...] = ()

    @property
    def ok(self) -> bool:
        """Return True if all finish gates passed."""
        return self.validation.ok

    def to_llm_feedback(self) -> str:
        """Format clear actionable instructions for the agent LLM to fix failures."""
        if self.ok:
            return "Finish checks passed; task ready to complete."
        lines = [
            "Cannot complete task yet; resolve the following before calling finish:"
        ]
        for err in self.validation.errors:
            lines.append(f"- {err}")
        if self.validation.missing_paths:
            lines.append(f"- Missing files: {', '.join(self.validation.missing_paths)}")
        if self.empty_paths:
            lines.append(
                f"- Empty deliverables (0 bytes): {', '.join(self.empty_paths)}"
            )
        if self.incomplete_todo_ids:
            ids = ", ".join(self.incomplete_todo_ids)
            lines.append(
                f"- Incomplete todos: {ids} "
                "(complete via todo_update or explain in assumptions)"
            )
        return "\n".join(lines)


class FinishValidator(FinishPort):
    """Validates finish readiness and implements FinishPort for FinishTool."""

    def __init__(
        self,
        *,
        workspace_root: Path | None = None,
        sandbox: SandboxPort | None = None,
        file_repo: FileRepoPort | None = None,
        collector: DeliverablesCollector | None = None,
        plan_provider: Callable[[], Plan | None] | None = None,
        require_non_empty: bool = True,
    ) -> None:
        self._collector = collector or DeliverablesCollector(
            file_repo=file_repo, workspace_root=workspace_root, sandbox=sandbox
        )
        self._plan_provider = plan_provider
        self._require_non_empty = require_non_empty

    def _active_incomplete_todos(
        self, plan: Plan | None, state: AgentRuntimeState | None
    ) -> list[str]:
        resolved = plan or (state.plan if state is not None else None)
        if resolved is None and self._plan_provider is not None:
            resolved = self._plan_provider()
        if resolved is None:
            return []
        return [
            f"{item.id} ({item.status.value}: {item.text})"
            for item in resolved.items
            if item.status != TodoStatus.done
        ]

    async def validate(
        self,
        task_id: TaskId | str,
        summary: str,
        deliverables: Sequence[DeliverableSpec],
        assumptions: Sequence[str] = (),
        *,
        plan: Plan | None = None,
        state: AgentRuntimeState | None = None,
    ) -> FinishCheckResult:
        """Validate summary, plan status, and workspace deliverables thoroughly."""
        tid = TaskId(str(task_id))
        errors: list[str] = []
        clean_assumptions = [a.strip() for a in assumptions if a.strip()]

        if not summary or not summary.strip():
            errors.append("Summary is empty; summarize key results before finishing.")

        incomplete = self._active_incomplete_todos(plan, state)
        incomplete_ids = tuple(entry.split(" ", 1)[0] for entry in incomplete)
        if incomplete and not clean_assumptions:
            errors.append(
                "Plan has incomplete todo items without justification in assumptions: "
                + "; ".join(incomplete)
            )

        collected = await self._collector.collect(
            tid, list(deliverables), require_exists=True
        )
        for path, reason in collected.rejected_paths:
            errors.append(f"Invalid deliverable path {path!r}: {reason}")
        if collected.missing_paths:
            errors.append(
                "Declared deliverables do not exist in workspace: "
                + ", ".join(collected.missing_paths)
            )

        empty_paths: list[str] = []
        if self._require_non_empty:
            for item in collected.items:
                if item.file_ref.size <= 0:
                    empty_paths.append(item.path)
            if empty_paths:
                errors.append(
                    "Deliverable files must not be empty (0 bytes): "
                    + ", ".join(empty_paths)
                )

        ok = not errors and not collected.missing_paths and not empty_paths
        validation = FinishValidation(
            ok=ok,
            deliverables=[item.file_ref for item in collected.items] if ok else [],
            missing_paths=list(collected.missing_paths),
            errors=errors,
        )
        return FinishCheckResult(
            validation=validation,
            incomplete_todo_ids=incomplete_ids,
            empty_paths=tuple(empty_paths),
        )

    async def validate_and_finalize(
        self,
        task_id: TaskId,
        summary: str,
        deliverables: list[DeliverableSpec],
        assumptions: list[str],
    ) -> FinishValidation:
        """Implement FinishPort.validate_and_finalize for FinishTool integration."""
        outcome = await self.validate(task_id, summary, deliverables, assumptions)
        return outcome.validation

    async def run_self_check(
        self,
        summary: str,
        *,
        mode_or_kind: str = "fast",
        judge: Any = None,
        revise: Any = None,
    ) -> Any:
        """Run optional pre-finish SelfChecker rubric loop (up to 2 revisions)."""
        from packages.agent_core.quality.self_check import SelfChecker

        if judge is None or revise is None:
            return None
        return await SelfChecker().run(
            summary, mode_or_kind=mode_or_kind, judge=judge, revise=revise
        )


__all__ = ["FinishCheckResult", "FinishValidator"]
