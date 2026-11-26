"""Versioned prompt registry with ownership, eval evidence, and rollback support."""

from __future__ import annotations

from packages.contracts.mlops import PromptVersion


class PromptRegistry:
    """Manages versioned prompts, active pointer, and version rollback."""

    def __init__(self) -> None:
        self._versions: dict[str, dict[str, PromptVersion]] = {}
        self._history: dict[str, list[str]] = {}
        self._active: dict[str, str] = {}

    def register(
        self, prompt: PromptVersion, *, activate: bool = False
    ) -> PromptVersion:
        by_ver = self._versions.setdefault(prompt.name, {})
        if prompt.version in by_ver:
            raise ValueError(f"Prompt {prompt.name}:{prompt.version} already exists")
        stored = prompt.model_copy(
            update={"status": "active" if activate else prompt.status}
        )
        by_ver[prompt.version] = stored
        if activate:
            self._activate_internal(prompt.name, prompt.version)
        return stored

    def activate(self, name: str, version: str) -> PromptVersion:
        if name not in self._versions or version not in self._versions[name]:
            raise KeyError(f"Prompt {name}:{version} not found")
        return self._activate_internal(name, version)

    def rollback(self, name: str, target_version: str | None = None) -> PromptVersion:
        """Roll back active prompt to target_version or the previous active version."""
        history = self._history.get(name, [])
        if target_version is None:
            if len(history) < 2:
                raise ValueError(
                    f"No previous version to roll back to for prompt {name!r}"
                )
            target_version = history[-2]
        elif name not in self._versions or target_version not in self._versions[name]:
            raise KeyError(f"Prompt {name}:{target_version} not found")
        return self._activate_internal(name, target_version)

    def get_active(self, name: str) -> PromptVersion:
        ver = self._active.get(name)
        if ver is None:
            raise KeyError(f"No active prompt for {name!r}")
        return self._versions[name][ver]

    def list_versions(self, name: str) -> list[PromptVersion]:
        return list(self._versions.get(name, {}).values())

    def _activate_internal(self, name: str, version: str) -> PromptVersion:
        prev = self._active.get(name)
        if prev is not None and prev != version:
            prev_obj = self._versions[name][prev]
            self._versions[name][prev] = prev_obj.model_copy(
                update={"status": "inactive"}
            )
        new_obj = self._versions[name][version].model_copy(update={"status": "active"})
        self._versions[name][version] = new_obj
        self._active[name] = version
        self._history.setdefault(name, []).append(version)
        return new_obj
