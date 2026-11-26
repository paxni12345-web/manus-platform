"""Research task runner verifying reference answers and citation accuracy."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class SourceDocument:
    doc_id: str
    title: str
    content: str
    url: str = ""


@dataclass(frozen=True, slots=True)
class ResearchTask:
    task_id: str
    question: str
    corpus: tuple[SourceDocument, ...]
    expected_answer_keywords: tuple[str, ...]
    required_citations: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True, slots=True)
class ResearchSubmission:
    answer: str
    cited_doc_ids: tuple[str, ...] = ()
    quoted_spans: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class CitationCheckResult:
    task_id: str
    passed: bool
    answer_coverage: float
    citation_precision: float
    citation_recall: float
    hallucinated_citations: tuple[str, ...] = ()
    invalid_quotes: tuple[str, ...] = ()


ResearchAgentFn = Callable[[ResearchTask], ResearchSubmission]


class ResearchTaskRunner:
    """Evaluates research answers against reference keywords and source citations."""

    def __init__(
        self, min_keyword_coverage: float = 0.8, min_citation_recall: float = 1.0
    ) -> None:
        self.min_keyword_coverage = min_keyword_coverage
        self.min_citation_recall = min_citation_recall

    def evaluate(
        self, task: ResearchTask, submission: ResearchSubmission
    ) -> CitationCheckResult:
        corpus_map = {doc.doc_id: doc for doc in task.corpus}
        cited = tuple(dict.fromkeys(submission.cited_doc_ids))
        hallucinated = tuple(doc_id for doc_id in cited if doc_id not in corpus_map)

        invalid_quotes: list[str] = []
        for doc_id, quote in submission.quoted_spans.items():
            doc = corpus_map.get(doc_id)
            if doc is None or self._norm(quote) not in self._norm(doc.content):
                invalid_quotes.append(doc_id)

        valid_cited = {
            doc_id
            for doc_id in cited
            if doc_id in corpus_map and doc_id not in invalid_quotes
        }
        precision = (
            len(valid_cited) / len(cited)
            if cited
            else (1.0 if not task.required_citations else 0.0)
        )

        required = set(task.required_citations)
        recall = len(valid_cited & required) / len(required) if required else 1.0

        norm_answer = self._norm(submission.answer)
        if task.expected_answer_keywords:
            matched_kw = sum(
                1
                for kw in task.expected_answer_keywords
                if self._norm(kw) in norm_answer
            )
            coverage = matched_kw / len(task.expected_answer_keywords)
        else:
            coverage = 1.0

        passed = (
            coverage >= self.min_keyword_coverage
            and recall >= self.min_citation_recall
            and not hallucinated
            and not invalid_quotes
        )
        return CitationCheckResult(
            task_id=task.task_id,
            passed=passed,
            answer_coverage=coverage,
            citation_precision=precision,
            citation_recall=recall,
            hallucinated_citations=hallucinated,
            invalid_quotes=tuple(invalid_quotes),
        )

    def run_task(
        self, task: ResearchTask, agent_fn: ResearchAgentFn
    ) -> CitationCheckResult:
        return self.evaluate(task, agent_fn(task))

    @staticmethod
    def _norm(text: str) -> str:
        return re.sub(r"\s+", " ", text.strip().lower())
