"""Progressive-disclosure skill loader for builtin, user, and org directories.

Callers: packages/agent_core/prompt_builder.py, read_skill/tool.py, and unit tests.
Constraints: Index loads only name+description+triggers; full body loaded on demand.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from packages.contracts.skill import SkillSource
from packages.skills.manifest import parse_skill_md
from packages.skills.registry import SkillRegistry


@dataclass(frozen=True, slots=True)
class SkillSummary:
    """Lightweight progressive-disclosure entry injected into system context."""

    name: str
    description: str
    source: SkillSource
    triggers: tuple[str, ...]


class SkillLoader:
    """Discovers SKILL.md files and provides progressive-disclosure loading."""

    def __init__(self, registry: SkillRegistry | None = None) -> None:
        self._registry = registry or SkillRegistry()
        self._dirs: dict[tuple[str, SkillSource], Path] = {}

    @property
    def registry(self) -> SkillRegistry:
        """Return the underlying SkillRegistry."""
        return self._registry

    def load_directory(self, root_dir: Path, source: SkillSource) -> int:
        """Scan `root_dir/<skill>/SKILL.md` and register summaries."""
        if not root_dir.exists() or not root_dir.is_dir():
            return 0
        loaded = 0
        for child in sorted(root_dir.iterdir()):
            if not child.is_dir():
                continue
            skill_md = child / "SKILL.md"
            if not skill_md.is_file():
                continue
            raw = skill_md.read_text(encoding="utf-8")
            rel_files = sorted(
                p.relative_to(child).as_posix() for p in child.rglob("*") if p.is_file()
            )
            manifest, body = parse_skill_md(raw, files=rel_files)
            self._registry.register(manifest, source, body=body)
            self._dirs[(manifest.name, source)] = child
            loaded += 1
        return loaded

    def get_context_summaries(self) -> list[SkillSummary]:
        """Return compact summaries (name + description) without full bodies."""
        return [
            SkillSummary(
                name=entry.manifest.name,
                description=entry.manifest.description,
                source=entry.source,
                triggers=tuple(entry.manifest.triggers),
            )
            for entry in self._registry.list_effective()
        ]

    def load_full_body(self, name: str) -> str | None:
        """Load the full SKILL.md markdown body for a skill on demand."""
        entry = self._registry.get(name)
        if entry is None:
            return None
        return entry.body

    def get_skill_dir(self, name: str) -> Path | None:
        """Return the filesystem directory of the effective skill, if disk-backed."""
        entry = self._registry.get(name)
        if entry is None:
            return None
        return self._dirs.get((entry.manifest.name, entry.source))


__all__ = ["SkillLoader", "SkillSummary"]
