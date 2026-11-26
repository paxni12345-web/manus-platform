"""Thai evaluation suite (instructions, register, official docs, OCR)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum


class ThaiCategory(StrEnum):
    instruction_following = "instruction_following"
    register_politeness = "register_politeness"
    official_document = "official_document"
    thai_ocr = "thai_ocr"


@dataclass(frozen=True, slots=True)
class ThaiTask:
    task_id: str
    category: ThaiCategory
    prompt: str
    required_terms: tuple[str, ...]
    forbidden_terms: tuple[str, ...] = ()
    reference_text: str = ""
    min_char_f1: float = 0.7


@dataclass(frozen=True, slots=True)
class ThaiEvalResult:
    task_id: str
    category: ThaiCategory
    passed: bool
    term_coverage: float
    forbidden_hits: tuple[str, ...]
    char_f1: float


ThaiAgentFn = Callable[[ThaiTask], str]


class ThaiSuiteRunner:
    """Pure-Python Thai evaluation runner without external NLP dependencies."""

    def evaluate(self, task: ThaiTask, output: str) -> ThaiEvalResult:
        normalized = output.strip()
        if task.required_terms:
            hits = sum(1 for term in task.required_terms if term in normalized)
            coverage = hits / len(task.required_terms)
        else:
            coverage = 1.0

        forbidden_hits = tuple(
            term for term in task.forbidden_terms if term in normalized
        )
        char_f1 = (
            self._char_bigram_f1(normalized, task.reference_text)
            if task.reference_text
            else 1.0
        )

        passed = coverage >= 1.0 and not forbidden_hits and char_f1 >= task.min_char_f1
        return ThaiEvalResult(
            task_id=task.task_id,
            category=task.category,
            passed=passed,
            term_coverage=coverage,
            forbidden_hits=forbidden_hits,
            char_f1=char_f1,
        )

    def run_task(self, task: ThaiTask, agent_fn: ThaiAgentFn) -> ThaiEvalResult:
        return self.evaluate(task, agent_fn(task))

    @staticmethod
    def _char_bigram_f1(pred: str, ref: str) -> float:
        pred_clean = "".join(pred.split())
        ref_clean = "".join(ref.split())
        if not pred_clean or not ref_clean:
            return 1.0 if pred_clean == ref_clean else 0.0
        pred_bg = [pred_clean[i : i + 2] for i in range(max(1, len(pred_clean) - 1))]
        ref_bg = [ref_clean[i : i + 2] for i in range(max(1, len(ref_clean) - 1))]
        ref_counts: dict[str, int] = {}
        for bg in ref_bg:
            ref_counts[bg] = ref_counts.get(bg, 0) + 1
        overlap = 0
        for bg in pred_bg:
            if ref_counts.get(bg, 0) > 0:
                overlap += 1
                ref_counts[bg] -= 1
        if overlap == 0:
            return 0.0
        precision = overlap / len(pred_bg)
        recall = overlap / len(ref_bg)
        return 2 * precision * recall / (precision + recall)
