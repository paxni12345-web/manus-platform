"""Unit tests for tasks_loader and missing fixture handling."""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.mlops.envs.tasks_loader import load_tasks_yaml


@pytest.mark.unit
def test_loads_generated_family_tasks_yaml() -> None:
    tasks_file = Path("packages/mlops/envs/families/env_file_organization/tasks.yaml")
    result = load_tasks_yaml(tasks_file)
    assert result.family == "env_file_organization"
    assert len(result.tasks) >= 1
    assert result.skipped_tasks == ()


@pytest.mark.unit
def test_skips_tasks_with_missing_fixtures(tmp_path: Path) -> None:
    (tmp_path / "present.txt").write_text("ok", encoding="utf-8")
    tasks_yaml = tmp_path / "tasks.yaml"
    tasks_yaml.write_text(
        """
family: custom_test
version: "2.0.0"
synthetic_only: true
tasks:
  - id: task_ok
    prompt: valid task
    fixtures:
      - present.txt
  - id: task_missing
    prompt: broken task
    fixtures:
      - missing.txt
""",
        encoding="utf-8",
    )
    result = load_tasks_yaml(tasks_yaml)
    assert [t.task_id for t in result.tasks] == ["task_ok"]
    assert result.skipped_tasks == ("task_missing",)

    with pytest.raises(FileNotFoundError, match="task_missing"):
        load_tasks_yaml(tasks_yaml, strict=True)
