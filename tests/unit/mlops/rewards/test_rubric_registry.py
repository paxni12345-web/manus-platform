"""Unit tests for versioned rubric registry."""

from __future__ import annotations

import pytest

from packages.mlops.rewards.rubric_registry import (
    Rubric,
    RubricCriterion,
    RubricRegistry,
)


@pytest.mark.unit
def test_rubric_registry_preserves_old_versions() -> None:
    registry = RubricRegistry()
    v1 = Rubric(
        rubric_id="r1",
        task_type="doc_writing",
        version="v1",
        criteria=(RubricCriterion(name="accuracy", description="Factually accurate"),),
    )
    v2 = Rubric(
        rubric_id="r2",
        task_type="doc_writing",
        version="v2",
        criteria=(
            RubricCriterion(name="accuracy", description="Factually accurate"),
            RubricCriterion(name="citations", description="Includes citations"),
        ),
    )
    registry.register(v1)
    registry.register(v2)

    assert registry.list_versions("doc_writing") == ("v1", "v2")
    assert registry.get("doc_writing", version="v1") == v1
    assert registry.get("doc_writing") == v2

    with pytest.raises(ValueError, match="already exists"):
        registry.register(v1)
