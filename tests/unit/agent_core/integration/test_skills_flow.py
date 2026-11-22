"""Unit tests for packages/agent_core/integration/skills_flow.py."""

from __future__ import annotations

import pytest

from packages.agent_core.integration.skills_flow import (
    SkillHeader,
    inject_skills_context,
)
from packages.contracts.common import TaskId, new_task_id
from packages.contracts.events.base import EventType


class _FakeEmitter:
    def __init__(self) -> None:
        self.events: list[tuple[EventType, dict[str, object]]] = []

    async def emit(
        self, task_id: TaskId, event_type: EventType, payload: dict[str, object]
    ) -> None:
        self.events.append((event_type, payload))


@pytest.mark.asyncio
async def test_skills_flow_recommends_relevant_skills() -> None:
    skills = [
        SkillHeader(
            name="docgen",
            description="Create PDF and DOCX reports",
            tags=("pdf", "report"),
            version="1.0.0",
        ),
        SkillHeader(
            name="kubernetes",
            description="Manage k8s clusters",
            tags=("k8s", "deploy"),
        ),
    ]
    emitter = _FakeEmitter()
    block = await inject_skills_context(
        task_id=new_task_id(),
        prompt="Generate a quarterly PDF report",
        available_skills=skills,
        emitter=emitter,
    )
    assert "docgen" in block
    assert "kubernetes" not in block
    assert len(emitter.events) == 1
    assert emitter.events[0][0] == EventType.skill_loaded
