"""Skill catalog index builder scanning skill directories into searchable entries.

Callers: Skill discovery UI, embedding_index, and unit tests.
Constraints: Imports only packages.contracts and packages.skills; <= 300 LOC.
"""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, Field

from packages.contracts.skill import SkillPermissions
from packages.skills.manifest import parse_skill_md


class SkillIndexEntry(BaseModel):
    """Structured index record for a discovered skill."""

    name: str
    category: str
    description: str
    triggers: list[str] = Field(default_factory=list)
    permissions: SkillPermissions = Field(default_factory=SkillPermissions)
    rel_path: str


def build_skill_index(root_dir: Path) -> list[SkillIndexEntry]:
    """Scan root_dir for SKILL.md files and build sorted SkillIndexEntry list."""
    if not root_dir.exists() or not root_dir.is_dir():
        return []
    entries: list[SkillIndexEntry] = []
    for skill_md in sorted(root_dir.rglob("SKILL.md")):
        skill_dir = skill_md.parent
        rel_dir = skill_dir.relative_to(root_dir)
        category = rel_dir.parts[0] if len(rel_dir.parts) >= 2 else "general"
        rel_files = sorted(
            p.relative_to(skill_dir).as_posix()
            for p in skill_dir.rglob("*")
            if p.is_file()
        )
        manifest, _ = parse_skill_md(
            skill_md.read_text(encoding="utf-8"),
            files=rel_files,
        )
        entries.append(
            SkillIndexEntry(
                name=manifest.name,
                category=category,
                description=manifest.description,
                triggers=list(manifest.triggers),
                permissions=manifest.permissions,
                rel_path=rel_dir.as_posix(),
            )
        )
    return sorted(entries, key=lambda item: (item.category, item.name))


__all__ = ["SkillIndexEntry", "build_skill_index"]
