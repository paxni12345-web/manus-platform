"""Progressive-disclosure skills context injection and matching flow.

Callers: agent_core/context_builder.py, agent_core/prompt_builder.py.
Constraints: Matches relevant skill headers by prompt/tags and emits skill_loaded.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from packages.contracts.common import TaskId
from packages.contracts.events.base import EventType
from packages.contracts.events.ext import SkillLoaded
from packages.contracts.tool import EventEmitterPort


@dataclass(frozen=True, slots=True)
class SkillHeader:
    """Lightweight skill metadata injected into context (progressive disclosure)."""

    name: str
    description: str
    tags: tuple[str, ...] = ()
    version: str | None = None


def match_relevant_skills(
    prompt: str,
    available_skills: Sequence[SkillHeader],
    *,
    max_skills: int = 5,
) -> list[SkillHeader]:
    """Rank and return skills whose name, tags, or description match prompt."""
    tokens = {
        tok.strip(".,!?:;\"'()").lower()
        for tok in prompt.split()
        if len(tok.strip(".,!?:;\"'()")) >= 3
    }
    scored: list[tuple[int, SkillHeader]] = []
    for skill in available_skills:
        haystack = " ".join([skill.name, skill.description, *skill.tags]).lower()
        score = sum(1 for tok in tokens if tok in haystack)
        if score > 0:
            scored.append((score, skill))

    scored.sort(key=lambda pair: (-pair[0], pair[1].name))
    return [s for _, s in scored[:max_skills]]


async def inject_skills_context(
    *,
    task_id: TaskId,
    prompt: str,
    available_skills: Sequence[SkillHeader],
    emitter: EventEmitterPort | None = None,
    max_skills: int = 5,
) -> str:
    """Build a concise skill index block and emit skill_loaded for top matches."""
    matched = match_relevant_skills(prompt, available_skills, max_skills=max_skills)
    if not matched:
        return ""

    lines = ["Available relevant skills (read SKILL.md before using):"]
    for skill in matched:
        lines.append(f"- {skill.name}: {skill.description}")
        if emitter is not None:
            payload = SkillLoaded(name=skill.name, version=skill.version).model_dump(
                mode="json"
            )
            await emitter.emit(task_id, EventType.skill_loaded, payload)

    return "\n".join(lines)
