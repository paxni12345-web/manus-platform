"""Skill registry with scope precedence (org > user > builtin) and enable/pin state.

Callers: packages/skills/loader.py, list_skills/tool.py, and unit tests.
Constraints: Deterministic precedence org > user > marketplace > builtin; <= 280 LOC.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from packages.contracts.skill import SkillManifest, SkillSource

_SOURCE_PRIORITY: Final[dict[SkillSource, int]] = {
    SkillSource.org: 4,
    SkillSource.user: 3,
    SkillSource.marketplace: 2,
    SkillSource.builtin: 1,
}


@dataclass(slots=True)
class RegisteredSkill:
    """Registry entry combining manifest, source, enabled flag, and pinned version."""

    manifest: SkillManifest
    source: SkillSource
    enabled: bool = True
    pinned_version: str | None = None
    body: str = ""


class SkillRegistry:
    """In-memory skill catalog resolving name collisions by scope precedence."""

    def __init__(self) -> None:
        self._entries: dict[tuple[str, SkillSource], RegisteredSkill] = {}

    def register(
        self,
        manifest: SkillManifest,
        source: SkillSource,
        *,
        body: str = "",
        enabled: bool = True,
    ) -> RegisteredSkill:
        """Register or update a skill at a specific source scope."""
        entry = RegisteredSkill(
            manifest=manifest,
            source=source,
            enabled=enabled,
            body=body,
        )
        self._entries[(manifest.name, source)] = entry
        return entry

    def set_enabled(self, name: str, source: SkillSource, enabled: bool) -> None:
        """Enable or disable a skill at the given scope."""
        entry = self._entries.get((name, source))
        if entry is not None:
            entry.enabled = enabled

    def pin_version(self, name: str, source: SkillSource, version: str | None) -> None:
        """Pin or unpin a skill version at the given scope."""
        entry = self._entries.get((name, source))
        if entry is not None:
            entry.pinned_version = version

    def get(
        self, name: str, *, include_disabled: bool = False
    ) -> RegisteredSkill | None:
        """Return highest-precedence entry for `name` (org > user > builtin)."""
        candidates = [
            entry
            for (entry_name, _), entry in self._entries.items()
            if entry_name == name and (include_disabled or entry.enabled)
        ]
        if not candidates:
            return None
        return max(candidates, key=lambda e: _SOURCE_PRIORITY[e.source])

    def list_effective(
        self, *, include_disabled: bool = False
    ) -> list[RegisteredSkill]:
        """Return deduplicated skills resolved by scope precedence."""
        by_name: dict[str, RegisteredSkill] = {}
        for entry in self._entries.values():
            if not include_disabled and not entry.enabled:
                continue
            existing = by_name.get(entry.manifest.name)
            if (
                existing is None
                or _SOURCE_PRIORITY[entry.source] > _SOURCE_PRIORITY[existing.source]
            ):
                by_name[entry.manifest.name] = entry
        return sorted(by_name.values(), key=lambda e: e.manifest.name)


__all__ = ["RegisteredSkill", "SkillRegistry"]
