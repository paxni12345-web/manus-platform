"""Skill relevance matcher ranking skills against a user task prompt.

Callers: packages/agent_core/context_builder.py, list_skills/tool.py, and tests.
Constraints: Fast keyword + trigger + token-overlap scoring; <= 280 LOC.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from packages.skills.loader import SkillSummary

_TOKEN_RE = re.compile(r"[a-z0-9\u0e00-\u0e7f]+", re.IGNORECASE)


def _tokenize(text: str) -> set[str]:
    return {tok.lower() for tok in _TOKEN_RE.findall(text) if len(tok) >= 2}


@dataclass(frozen=True, slots=True)
class MatchedSkill:
    """Ranked skill match result."""

    summary: SkillSummary
    score: float


class SkillMatcher:
    """Ranks available skills by trigger, name, and description overlap."""

    def rank(
        self,
        query: str,
        summaries: list[SkillSummary],
        *,
        limit: int = 5,
    ) -> list[MatchedSkill]:
        """Return top-k skills sorted by descending relevance score."""
        q_lower = query.lower()
        q_tokens = _tokenize(query)
        scored: list[MatchedSkill] = []

        for summary in summaries:
            score = 0.0
            name_norm = summary.name.replace("-", " ").lower()
            if summary.name.lower() in q_lower or name_norm in q_lower:
                score += 5.0
            for trigger in summary.triggers:
                t_lower = trigger.lower()
                if t_lower in q_lower:
                    score += 3.0
                else:
                    overlap = len(q_tokens & _tokenize(t_lower))
                    score += 1.5 * overlap
            desc_tokens = _tokenize(summary.description)
            if desc_tokens and q_tokens:
                overlap_ratio = len(q_tokens & desc_tokens) / max(1, len(q_tokens))
                score += 2.0 * overlap_ratio
            if score > 0.0:
                scored.append(MatchedSkill(summary=summary, score=round(score, 4)))

        scored.sort(key=lambda item: (-item.score, item.summary.name))
        return scored[:limit]


__all__ = ["MatchedSkill", "SkillMatcher"]
