"""Unit tests for research task runner and citation accuracy."""

from __future__ import annotations

from packages.mlops.evals_lab.runners.research_tasks import (
    ResearchSubmission,
    ResearchTask,
    ResearchTaskRunner,
    SourceDocument,
)


def _sample_task() -> ResearchTask:
    return ResearchTask(
        task_id="res-1",
        question="What is the SLA for auto-rollback?",
        corpus=(
            SourceDocument(
                doc_id="doc-sla",
                title="Rollout Policy",
                content=(
                    "Guardrail degradation triggers auto-rollback within 60 seconds."
                ),
            ),
        ),
        expected_answer_keywords=("auto-rollback", "60 seconds"),
        required_citations=("doc-sla",),
    )


def test_research_runner_verifies_valid_citations_and_quotes() -> None:
    runner = ResearchTaskRunner()
    task = _sample_task()
    submission = ResearchSubmission(
        answer="Auto-rollback occurs within 60 seconds on guardrail drop.",
        cited_doc_ids=("doc-sla",),
        quoted_spans={"doc-sla": "auto-rollback within 60 seconds"},
    )
    res = runner.evaluate(task, submission)
    assert res.passed is True
    assert res.citation_precision == 1.0
    assert res.citation_recall == 1.0
    assert not res.hallucinated_citations
    assert not res.invalid_quotes


def test_research_runner_rejects_hallucinated_citation() -> None:
    runner = ResearchTaskRunner()
    task = _sample_task()
    submission = ResearchSubmission(
        answer="Auto-rollback occurs within 60 seconds.",
        cited_doc_ids=("doc-nonexistent",),
    )
    res = runner.evaluate(task, submission)
    assert res.passed is False
    assert res.hallucinated_citations == ("doc-nonexistent",)
