"""Unit tests for SchemaRegistry version enforcement."""

from __future__ import annotations

import pytest

from packages.mlops.warehouse.schema_registry import (
    AnalyticsTableSchema,
    SchemaRegistry,
    SchemaVersionConflictError,
)


def test_schema_change_requires_version_bump() -> None:
    registry = SchemaRegistry()
    v1 = AnalyticsTableSchema(
        table_name="task_metrics",
        version=1,
        columns={"task_id": "string", "outcome": "string"},
    )
    registry.register(v1)

    changed_same_ver = AnalyticsTableSchema(
        table_name="task_metrics",
        version=1,
        columns={"task_id": "string", "outcome": "string", "cost_usd": "decimal"},
    )
    with pytest.raises(SchemaVersionConflictError):
        registry.register(changed_same_ver)

    v2 = AnalyticsTableSchema(
        table_name="task_metrics",
        version=2,
        columns={"task_id": "string", "outcome": "string", "cost_usd": "decimal"},
    )
    registry.register(v2)
    assert registry.get_latest("task_metrics").version == 2
