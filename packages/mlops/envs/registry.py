"""Environment registry for discovering RL environments by ID or category."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from packages.mlops.envs.base import Environment


@dataclass(frozen=True, slots=True)
class EnvRegistration:
    """Metadata and factory for a registered RL environment."""

    env_id: str
    category: str
    factory: Callable[[], Environment]
    description: str = ""


class EnvRegistry:
    """In-memory registry preventing duplicate environment IDs."""

    def __init__(self) -> None:
        self._envs: dict[str, EnvRegistration] = {}

    def register(
        self,
        env_id: str,
        category: str,
        factory: Callable[[], Environment],
        *,
        description: str = "",
    ) -> EnvRegistration:
        """Register an environment factory; raises ValueError on duplicate ID."""
        if not env_id.strip():
            raise ValueError("env_id must not be empty")
        if env_id in self._envs:
            raise ValueError(f"Environment ID {env_id!r} is already registered")
        reg = EnvRegistration(
            env_id=env_id,
            category=category,
            factory=factory,
            description=description,
        )
        self._envs[env_id] = reg
        return reg

    def get(self, env_id: str) -> EnvRegistration:
        """Return registration for `env_id` or raise KeyError."""
        if env_id not in self._envs:
            raise KeyError(f"Environment ID {env_id!r} not found")
        return self._envs[env_id]

    def create(self, env_id: str) -> Environment:
        """Instantiate an environment by ID."""
        return self.get(env_id).factory()

    def find_by_category(self, category: str) -> tuple[EnvRegistration, ...]:
        """Return all registrations matching `category` sorted by ID."""
        return tuple(
            reg for _, reg in sorted(self._envs.items()) if reg.category == category
        )

    def list_ids(self) -> tuple[str, ...]:
        """Return all registered environment IDs in sorted order."""
        return tuple(sorted(self._envs))
