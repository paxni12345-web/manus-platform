"""Loader for environment tasks.yaml files with fixture existence checks."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


@dataclass(frozen=True, slots=True)
class TaskSpec:
    """Single task definition parsed from tasks.yaml."""

    task_id: str
    prompt: str
    expected_status: str
    max_steps: int
    fixtures: tuple[str, ...] = ()
    version: str = "1.0.0"


@dataclass(frozen=True, slots=True)
class TaskLoadResult:
    """Loaded tasks along with any tasks skipped due to missing fixtures."""

    family: str
    synthetic_only: bool
    version: str
    tasks: tuple[TaskSpec, ...]
    skipped_tasks: tuple[str, ...]


def load_tasks_yaml(
    tasks_path: Path,
    *,
    fixtures_root: Path | None = None,
    strict: bool = False,
) -> TaskLoadResult:
    """Load tasks.yaml and skip (or reject if strict) tasks with missing fixtures."""
    raw_text = tasks_path.read_text(encoding="utf-8")
    data: Any = yaml.safe_load(raw_text)
    if not isinstance(data, dict):
        raise ValueError(f"Expected mapping in {tasks_path}, got {type(data).__name__}")

    family = str(data.get("family", tasks_path.parent.name))
    synthetic_only = bool(data.get("synthetic_only", True))
    version = str(data.get("version", "1.0.0"))
    root = fixtures_root if fixtures_root is not None else tasks_path.parent

    raw_tasks = data.get("tasks", [])
    if not isinstance(raw_tasks, list):
        raise ValueError(f"'tasks' in {tasks_path} must be a list")

    loaded: list[TaskSpec] = []
    skipped: list[str] = []

    for item in raw_tasks:
        if not isinstance(item, dict):
            continue
        task_id = str(item["id"])
        raw_fixtures = item.get("fixtures", []) or []
        fixtures = tuple(str(f) for f in raw_fixtures)
        missing = [f for f in fixtures if not (root / f).exists()]
        if missing:
            if strict:
                raise FileNotFoundError(
                    f"Task {task_id!r} has missing fixtures: {missing}"
                )
            skipped.append(task_id)
            continue
        loaded.append(
            TaskSpec(
                task_id=task_id,
                prompt=str(item.get("prompt", "")),
                expected_status=str(item.get("expected_status", "passed")),
                max_steps=int(item.get("max_steps", 12)),
                fixtures=fixtures,
                version=str(item.get("version", version)),
            )
        )

    return TaskLoadResult(
        family=family,
        synthetic_only=synthetic_only,
        version=version,
        tasks=tuple(loaded),
        skipped_tasks=tuple(skipped),
    )
