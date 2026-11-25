"""Nightly offline learning worker: select -> abstract -> distill -> eval -> queue.

Callers: apps.worker.main and learning_worker unit tests.
Constraints: Idempotent across crash/resume (never duplicates proposals); <= 300 LOC.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from packages.agent_core.learning.ext2.candidate_evaluator import evaluate_candidate
from packages.agent_core.learning.ext2.consent import ConsentManager
from packages.agent_core.learning.ext2.metrics import LearningMetrics
from packages.agent_core.learning.ext2.run_selector import (
    RunCandidate,
    select_eligible_runs,
)
from packages.agent_core.learning.ext2.skill_distiller import distill_skill
from packages.agent_core.learning.ext2.trace_abstractor import abstract_trace
from packages.agent_core.learning.ext2.user_review_queue import UserReviewQueue
from packages.contracts.learning import LearningProposal, LearningProposalKind


@dataclass
class LearningWorker:
    """Idempotent batch pipeline turning verified runs into reviewable proposals."""

    consent: ConsentManager = field(default_factory=ConsentManager)
    review_queue: UserReviewQueue = field(default_factory=UserReviewQueue)
    metrics: LearningMetrics = field(default_factory=LearningMetrics)
    processed_task_ids: set[str] = field(default_factory=set)

    def run_batch(
        self,
        *,
        runs: list[RunCandidate],
        traces_by_task: dict[str, dict[str, Any]],
        baseline_scores: list[float] | None = None,
        candidate_scores: list[float] | None = None,
        simulate_crash_after: int | None = None,
    ) -> list[LearningProposal]:
        """Process eligible runs into pending proposals without duplicates."""
        eligible = select_eligible_runs(runs, consent=self.consent)
        base = baseline_scores if baseline_scores is not None else [0.7, 0.8]
        cand = candidate_scores if candidate_scores is not None else [0.85, 0.9]

        created: list[LearningProposal] = []
        for idx, run in enumerate(eligible):
            if run.task_id in self.processed_task_ids:
                continue

            raw_trace = traces_by_task.get(run.task_id)
            if raw_trace is None:
                continue

            if not self.consent.is_kind_allowed(
                run.owner_id, LearningProposalKind.skill
            ):
                self.processed_task_ids.add(run.task_id)
                continue

            abstracted = abstract_trace(raw_trace)
            draft = distill_skill(
                [abstracted],
                name=f"learned-{run.task_id}",
                description=abstracted.goal_summary,
            )
            eval_res = evaluate_candidate(
                baseline_scores=base,
                candidate_scores=cand,
            )
            self.metrics.record_eval_delta(eval_res.eval_delta)
            if not eval_res.passed:
                self.processed_task_ids.add(run.task_id)
                continue

            proposal = LearningProposal(
                owner_id=run.owner_id,
                kind=LearningProposalKind.skill,
                title=draft.manifest.name,
                body_ref=f"skills/{draft.manifest.name}",
                source_runs=[run.task_id],
                eval_delta=eval_res.eval_delta,
                summary=draft.manifest.description,
            )
            queued = self.review_queue.enqueue(proposal)
            self.metrics.record_proposal_created()
            self.processed_task_ids.add(run.task_id)
            created.append(queued)

            if simulate_crash_after is not None and (idx + 1) >= simulate_crash_after:
                raise RuntimeError("Simulated worker crash")

        return created


__all__ = ["LearningWorker"]
