"""Thai language benchmark suite (reading, writing, instructions, code comments).

Callers: Quality eval runners and unit tests.
Constraints: Records results into ModelScoreboard; supports offline mock invoke_fn.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from enum import StrEnum

from packages.contracts.llm import (
    LLMMessage,
    LLMRequest,
    LLMResponse,
    LLMRole,
    TextBlock,
)
from packages.llm.quality.model_scoreboard import ModelScoreboard


class ThaiBenchmarkCategory(StrEnum):
    """Thai capability dimensions evaluated by the benchmark suite."""

    reading = "reading"
    writing = "writing"
    instruction_following = "instruction_following"
    thai_code_comments = "thai_code_comments"


@dataclass(frozen=True, slots=True)
class ThaiBenchmarkCase:
    """Single Thai benchmark prompt and expected keyword/rubric checks."""

    case_id: str
    category: ThaiBenchmarkCategory
    prompt: str
    expected_keywords: tuple[str, ...]
    require_thai_script: bool = True


@dataclass(frozen=True, slots=True)
class ThaiBenchmarkReport:
    """Summary of running ThaiBenchmarkSuite for one model."""

    model_id: str
    total_cases: int
    passed_cases: int
    average_score: float


def default_thai_benchmark_suite() -> tuple[ThaiBenchmarkCase, ...]:
    """Return built-in Thai reading, writing, instruction, and code-comment cases."""
    return (
        ThaiBenchmarkCase(
            case_id="th-read-1",
            category=ThaiBenchmarkCategory.reading,
            prompt="สรุปใจความสำคัญ: ระบบสำรองข้อมูลทำงานทุกวันเวลา 02:00 น.",
            expected_keywords=("02:00", "สำรอง"),
        ),
        ThaiBenchmarkCase(
            case_id="th-write-1",
            category=ThaiBenchmarkCategory.writing,
            prompt="เขียนข้อความแจ้งเตือนสั้นๆ เป็นภาษาไทยว่างานเสร็จสมบูรณ์แล้ว",
            expected_keywords=("เสร็จ",),
        ),
        ThaiBenchmarkCase(
            case_id="th-inst-1",
            category=ThaiBenchmarkCategory.instruction_following,
            prompt="ตอบเป็นรายการสั้นๆ 2 ข้อเกี่ยวกับความปลอดภัย API โดยใช้คำว่า คีย์ และ สิทธิ์",
            expected_keywords=("คีย์", "สิทธิ์"),
        ),
        ThaiBenchmarkCase(
            case_id="th-code-1",
            category=ThaiBenchmarkCategory.thai_code_comments,
            prompt="เขียนฟังก์ชัน Python add(a, b) พร้อมคอมเมนต์ภาษาไทยอธิบายพารามิเตอร์",
            expected_keywords=("def add", "#"),
        ),
    )


def _has_thai_chars(text: str) -> bool:
    return any("\u0e00" <= ch <= "\u0e7f" for ch in text)


class ThaiBenchmarkRunner:
    """Executes Thai benchmark cases and records scores on ModelScoreboard."""

    def __init__(
        self,
        *,
        scoreboard: ModelScoreboard | None = None,
        cases: Sequence[ThaiBenchmarkCase] | None = None,
    ) -> None:
        self._scoreboard = scoreboard or ModelScoreboard()
        self._cases = (
            tuple(cases) if cases is not None else default_thai_benchmark_suite()
        )

    @property
    def scoreboard(self) -> ModelScoreboard:
        """Return the ModelScoreboard updated by this runner."""
        return self._scoreboard

    async def run(
        self,
        model_id: str,
        invoke_fn: Callable[[LLMRequest], Awaitable[LLMResponse]],
    ) -> ThaiBenchmarkReport:
        """Run all benchmark cases for model_id and record results in scoreboard."""
        total_score = 0.0
        passed_count = 0

        for case in self._cases:
            req = LLMRequest(
                model=model_id,
                messages=[
                    LLMMessage(role=LLMRole.user, content=[TextBlock(text=case.prompt)])
                ],
                temperature=0.0,
            )
            resp = await invoke_fn(req)
            text = "".join(b.text for b in resp.content if isinstance(b, TextBlock))
            kw_hits = sum(1 for kw in case.expected_keywords if kw in text)
            kw_ratio = (
                kw_hits / len(case.expected_keywords) if case.expected_keywords else 1.0
            )
            thai_ok = (not case.require_thai_script) or _has_thai_chars(text)
            score = kw_ratio if thai_ok else kw_ratio * 0.5
            passed = score >= 0.8 and thai_ok
            total_score += score
            if passed:
                passed_count += 1
            self._scoreboard.record_eval(
                model_id=model_id,
                task_type=f"thai:{case.category.value}",
                score=score,
                passed=passed,
            )

        n = len(self._cases)
        return ThaiBenchmarkReport(
            model_id=model_id,
            total_cases=n,
            passed_cases=passed_count,
            average_score=(total_score / n) if n else 0.0,
        )


__all__ = [
    "ThaiBenchmarkCase",
    "ThaiBenchmarkCategory",
    "ThaiBenchmarkReport",
    "ThaiBenchmarkRunner",
    "default_thai_benchmark_suite",
]
