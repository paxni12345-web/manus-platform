"""Grader evaluating rubric criteria via injected LLMClient or LLMProvider offline.

Callers: evals/runner.py and unit tests.
Constraints: Uses LLMClient/LLMProvider abstraction strictly; zero direct network calls.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from typing import Any

from evals.grader_base import EvalTargetContext, GradeResult, extract_target_text
from packages.contracts.llm import LLMMessage, LLMRequest, LLMRole, TextBlock

_JSON_BLOCK_RE = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.DOTALL)


def _parse_judge_json(raw_text: str) -> tuple[bool, float, str]:
    cleaned = raw_text.strip()
    if m := _JSON_BLOCK_RE.search(cleaned):
        cleaned = m.group(1)
    elif "{" in cleaned and "}" in cleaned:
        cleaned = cleaned[cleaned.find("{") : cleaned.rfind("}") + 1]
    data = json.loads(cleaned)
    raw_score = float(data.get("score", 1.0 if data.get("passed") else 0.0))
    score = max(0.0, min(1.0, raw_score))
    passed = bool(data.get("passed", score >= 0.7))
    notes = str(data.get("notes") or data.get("reason") or "")
    return passed, round(score, 4), notes


class LlmJudgeGrader:
    """Grades qualitative rubrics by querying an injected LLMClient or LLMProvider."""

    grader_type = "llm_judge"

    def __init__(
        self, llm_client: Any = None, *, default_model: str = "claude-sonnet-4-6"
    ) -> None:
        self._llm_client = llm_client
        self._default_model = default_model

    async def grade(
        self, ctx: EvalTargetContext, params: Mapping[str, Any]
    ) -> GradeResult:
        """Send rubric + extracted target artifact to the configured judge backend."""
        rubric = str(params.get("rubric", "")).strip()
        if not rubric:
            return GradeResult(
                grader_type=self.grader_type,
                passed=False,
                score=0.0,
                notes="Missing 'rubric' parameter",
            )

        text, err = extract_target_text(ctx, params)
        if err is not None:
            return GradeResult(
                grader_type=self.grader_type, passed=False, score=0.0, notes=err
            )

        backend = (
            ctx.extra.get("llm_client")
            or ctx.extra.get("llm_provider")
            or self._llm_client
        )
        if backend is None:
            return GradeResult(
                grader_type=self.grader_type,
                passed=False,
                score=0.0,
                notes="No llm_client or llm_provider configured for llm_judge",
            )

        model = str(params.get("model") or self._default_model)
        prompt = (
            f"Task: {ctx.task_id}\nRubric: {rubric}\n\n"
            f"Artifact Content:\n{text[:8000]}\n\n"
            "Respond strictly as JSON: "
            '{"passed": bool, "score": 0.0..1.0, "notes": str}'
        )
        req = LLMRequest(
            model=model,
            system="You are a strict evaluation judge. Output JSON only.",
            messages=[LLMMessage(role=LLMRole.user, content=[TextBlock(text=prompt)])],
            temperature=0.0,
            max_tokens=512,
        )
        try:
            resp = await _invoke_backend(backend, req, task_id=ctx.task_id)
            raw_text = resp.text_content if hasattr(resp, "text_content") else str(resp)
            passed, score, notes = _parse_judge_json(raw_text)
        except Exception as exc:
            return GradeResult(
                grader_type=self.grader_type,
                passed=False,
                score=0.0,
                notes=f"llm_judge parse/call error: {exc}",
            )

        min_score = float(params.get("min_score", 0.7))
        passed = passed and score >= min_score
        return GradeResult(
            grader_type=self.grader_type,
            passed=passed,
            score=score,
            notes=notes or f"judge score={score}",
            details={"model": model, "min_score": min_score},
        )


async def _invoke_backend(backend: Any, req: LLMRequest, *, task_id: str) -> Any:
    if hasattr(backend, "fallback_chain") or hasattr(backend, "usage_recorder"):
        return await backend.chat(req, task_id=task_id)
    return await backend.chat(req)
