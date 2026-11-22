"""Versioned prompt registry with changelog, eval linkage, and rollback.

Callers: agent_core/learning/__init__.py, agent_core/prompt_builder.py.
Constraints: Immutable PromptVersion snapshots; supports rollback to prior version.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class PromptVersion:
    """Single immutable prompt version with changelog and optional eval score."""

    name: str
    version: int
    template: str
    changelog: str = ""
    eval_score: float | None = None


@dataclass(slots=True)
class _PromptTrack:
    versions: list[PromptVersion] = field(default_factory=list)
    active_version: int = 0


class PromptRegistry:
    """In-memory versioned prompt store supporting eval tracking and rollback."""

    def __init__(self) -> None:
        self._tracks: dict[str, _PromptTrack] = {}

    def register(
        self,
        name: str,
        template: str,
        *,
        changelog: str = "",
        eval_score: float | None = None,
    ) -> PromptVersion:
        """Publish a new incremental version of prompt name and set it active."""
        track = self._tracks.setdefault(name, _PromptTrack())
        ver_num = len(track.versions) + 1
        pv = PromptVersion(
            name=name,
            version=ver_num,
            template=template,
            changelog=changelog,
            eval_score=eval_score,
        )
        track.versions.append(pv)
        track.active_version = ver_num
        return pv

    def get_active(self, name: str) -> PromptVersion:
        """Return the currently active PromptVersion for name."""
        track = self._tracks.get(name)
        if track is None or track.active_version == 0:
            raise KeyError(f"Prompt {name!r} not found")
        return track.versions[track.active_version - 1]

    def rollback(self, name: str, to_version: int) -> PromptVersion:
        """Roll back active prompt version for name to an earlier version."""
        track = self._tracks.get(name)
        if track is None:
            raise KeyError(f"Prompt {name!r} not found")
        if to_version < 1 or to_version > len(track.versions):
            raise ValueError(f"Invalid version {to_version} for prompt {name!r}")
        track.active_version = to_version
        return track.versions[to_version - 1]
