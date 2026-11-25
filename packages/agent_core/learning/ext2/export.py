"""Export user playbooks and reflection lessons into a readable bundle.

Callers: API learning router, PDPA export.
Constraints: JSON-serializable and human-readable Markdown export; <= 300 LOC.
"""

from __future__ import annotations

import json
from typing import Any

from packages.agent_core.learning.ext2.playbook_builder import PlaybookEntry
from packages.agent_core.learning.ext2.reflection_store import ReflectionLesson
from packages.contracts.common import utc_now


def export_learning_bundle(
    *,
    owner_id: str,
    playbooks: list[PlaybookEntry],
    lessons: list[ReflectionLesson],
) -> dict[str, Any]:
    """Build a complete, readable export payload of a user's learned artifacts."""
    owned_playbooks = [p for p in playbooks if p.owner_id == owner_id]
    owned_lessons = [lesson for lesson in lessons if lesson.owner_id == owner_id]

    md_lines = [f"# Learning Export for {owner_id}", "", "## Playbooks"]
    if not owned_playbooks:
        md_lines.append("- None")
    for pb in owned_playbooks:
        md_lines.append(f"- **{pb.title}** ({pb.scope}): {', '.join(pb.guidelines)}")

    md_lines.extend(["", "## Lessons"])
    if not owned_lessons:
        md_lines.append("- None")
    for ls in owned_lessons:
        md_lines.append(f"- [{ls.task_type}] {ls.text}")

    return {
        "owner_id": owner_id,
        "exported_at": utc_now().isoformat(),
        "playbooks": [p.model_dump(mode="json") for p in owned_playbooks],
        "lessons": [lesson.model_dump(mode="json") for lesson in owned_lessons],
        "markdown": "\n".join(md_lines) + "\n",
    }


def export_learning_json(
    *,
    owner_id: str,
    playbooks: list[PlaybookEntry],
    lessons: list[ReflectionLesson],
) -> str:
    """Serialize the learning export bundle as formatted JSON."""
    bundle = export_learning_bundle(
        owner_id=owner_id, playbooks=playbooks, lessons=lessons
    )
    return json.dumps(bundle, indent=2, ensure_ascii=False)


__all__ = ["export_learning_bundle", "export_learning_json"]
