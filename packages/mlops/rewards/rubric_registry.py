"""Versioned rubric storage per task type."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime


@dataclass(frozen=True, slots=True)
class RubricCriterion:
    """Single scored dimension in an evaluation rubric."""

    name: str
    description: str
    weight: float = 1.0
    max_score: float = 1.0
    keywords: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.weight <= 0.0:
            raise ValueError(f"Criterion weight must be positive, got {self.weight}")
        if self.max_score <= 0.0:
            raise ValueError(
                f"Criterion max_score must be positive, got {self.max_score}"
            )


@dataclass(frozen=True, slots=True)
class Rubric:
    """Immutable versioned rubric for a task category."""

    rubric_id: str
    task_type: str
    version: str
    criteria: tuple[RubricCriterion, ...]
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def __post_init__(self) -> None:
        if not self.criteria:
            raise ValueError("Rubric must contain at least one criterion")


class RubricRegistry:
    """In-memory versioned registry preserving all historical rubric versions."""

    def __init__(self) -> None:
        self._store: dict[str, dict[str, Rubric]] = {}
        self._order: dict[str, list[str]] = {}

    def register(self, rubric: Rubric) -> None:
        """Register a rubric version; raises ValueError if version already exists."""
        versions = self._store.setdefault(rubric.task_type, {})
        if rubric.version in versions:
            raise ValueError(
                f"Rubric {rubric.task_type!r} version {rubric.version!r} already exists"
            )
        versions[rubric.version] = rubric
        self._order.setdefault(rubric.task_type, []).append(rubric.version)

    def get(self, task_type: str, version: str | None = None) -> Rubric:
        """Retrieve a specific rubric version, or the latest if version is None."""
        versions = self._store.get(task_type)
        if not versions:
            raise KeyError(f"No rubrics registered for task_type {task_type!r}")
        if version is None:
            latest_ver = self._order[task_type][-1]
            return versions[latest_ver]
        if version not in versions:
            raise KeyError(f"Rubric {task_type!r} version {version!r} not found")
        return versions[version]

    def list_versions(self, task_type: str) -> tuple[str, ...]:
        """Return registered versions for a task type in registration order."""
        return tuple(self._order.get(task_type, ()))
