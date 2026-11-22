"""Compaction audit: verifies probe questions survive compaction or rolls back."""

from __future__ import annotations

from pydantic import BaseModel, Field

from packages.context.ext2.strategies.base import (
    CompactionPlan,
    CompactionStrategy,
    ContextState,
    apply_plan,
)


class ProbeQuestion(BaseModel):
    """Post-compaction survival probe checking that expected terms remain."""

    probe_id: str = Field(min_length=1)
    question: str = Field(min_length=1)
    expected_terms: list[str] = Field(min_length=1)
    required: bool = True


class AuditResult(BaseModel):
    """Outcome of auditing a compacted ContextState against probe questions."""

    passed: bool
    passed_probe_ids: list[str] = Field(default_factory=list)
    failed_probe_ids: list[str] = Field(default_factory=list)
    rolled_back: bool = False
    resulting_state: ContextState


class CompactionAuditor:
    """Runs probe checks after compaction and rolls back if a required probe fails."""

    def _state_corpus(self, state: ContextState) -> str:
        parts = [
            state.goal,
            *state.pinned_facts,
            *state.todos,
            *(item.content for item in state.items),
        ]
        return "\n".join(parts).lower()

    def evaluate(
        self,
        state: ContextState,
        probes: list[ProbeQuestion],
    ) -> tuple[list[str], list[str]]:
        """Return (passed_ids, failed_ids) for probes against state."""
        corpus = self._state_corpus(state)
        passed: list[str] = []
        failed: list[str] = []
        for probe in probes:
            if all(term.lower() in corpus for term in probe.expected_terms):
                passed.append(probe.probe_id)
            else:
                failed.append(probe.probe_id)
        return passed, failed

    def compact_with_audit(
        self,
        state: ContextState,
        strategy: CompactionStrategy,
        budget: int,
        probes: list[ProbeQuestion],
    ) -> tuple[CompactionPlan, AuditResult]:
        """Apply plan and roll back to original state if required probes fail."""
        plan = strategy.plan(state, budget)
        compacted = apply_plan(state, plan)
        passed_ids, failed_ids = self.evaluate(compacted, probes)
        required_ids = {p.probe_id for p in probes if p.required}
        required_failed = [pid for pid in failed_ids if pid in required_ids]

        if required_failed:
            return plan, AuditResult(
                passed=False,
                passed_probe_ids=passed_ids,
                failed_probe_ids=failed_ids,
                rolled_back=True,
                resulting_state=state,
            )
        return plan, AuditResult(
            passed=True,
            passed_probe_ids=passed_ids,
            failed_probe_ids=failed_ids,
            rolled_back=False,
            resulting_state=compacted,
        )
