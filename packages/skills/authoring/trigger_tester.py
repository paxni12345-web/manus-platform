"""Trigger accuracy tester verifying prompt-to-skill matching.

Callers: Skill authoring suite and CI quality checks.
Constraints: Pure deterministic token/trigger matching; <= 300 LOC.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, field

from packages.contracts.skill import SkillManifest

_TOKEN_RE = re.compile(r"[a-z0-9\u0E00-\u0E7F]+", re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class TriggerCase:
    """Single prompt expectation mapping to a skill name or None."""

    prompt: str
    expected_skill: str | None


@dataclass(frozen=True, slots=True)
class TriggerTestResult:
    """Outcome for one TriggerCase."""

    case: TriggerCase
    matched_skill: str | None
    passed: bool


@dataclass(frozen=True, slots=True)
class TriggerSuiteReport:
    """Aggregated trigger accuracy metrics across test cases."""

    total: int
    passed_count: int
    accuracy: float
    ok: bool
    results: list[TriggerTestResult] = field(default_factory=list)


def _tokens(text: str) -> set[str]:
    return {tok.lower() for tok in _TOKEN_RE.findall(text)}


def match_skill(
    prompt: str,
    manifests: Sequence[SkillManifest],
    *,
    min_score: float = 0.25,
) -> str | None:
    """Return the best-matching skill name for prompt, or None below threshold."""
    prompt_lower = prompt.lower()
    prompt_tokens = _tokens(prompt)
    if not prompt_tokens:
        return None

    best_name: str | None = None
    best_score = 0.0
    for manifest in manifests:
        score = 0.0
        for trig in manifest.triggers:
            t_low = trig.lower().strip()
            if t_low and t_low in prompt_lower:
                score += 1.0
        desc_text = f"{manifest.name.replace('-', ' ')} {manifest.description}"
        desc_tokens = _tokens(desc_text)
        if desc_tokens:
            overlap = len(prompt_tokens & desc_tokens) / len(prompt_tokens)
            score += overlap
        if score > best_score:
            best_score = score
            best_name = manifest.name

    return best_name if best_score >= min_score else None


def run_trigger_suite(
    cases: Sequence[TriggerCase],
    manifests: Sequence[SkillManifest],
    *,
    min_accuracy: float = 0.8,
    min_score: float = 0.25,
) -> TriggerSuiteReport:
    """Evaluate prompt trigger accuracy against a list of SkillManifests."""
    results: list[TriggerTestResult] = []
    passed_count = 0
    for case in cases:
        matched = match_skill(case.prompt, manifests, min_score=min_score)
        ok = matched == case.expected_skill
        if ok:
            passed_count += 1
        results.append(TriggerTestResult(case=case, matched_skill=matched, passed=ok))

    total = len(cases)
    accuracy = (passed_count / total) if total > 0 else 1.0
    return TriggerSuiteReport(
        total=total,
        passed_count=passed_count,
        accuracy=accuracy,
        ok=accuracy >= min_accuracy,
        results=results,
    )


__all__ = [
    "TriggerCase",
    "TriggerSuiteReport",
    "TriggerTestResult",
    "match_skill",
    "run_trigger_suite",
]
