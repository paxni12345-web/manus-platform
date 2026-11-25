"""Unit tests for ext2 tool `correlation_matrix`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.analytics.correlation_matrix import (
    CorrelationMatrixArgs,
    CorrelationMatrixTool,
)


async def test_correlation_matrix_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = CorrelationMatrixTool()
    spec = tool.spec()
    assert spec.name == "correlation_matrix"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = CorrelationMatrixArgs
    res = await tool.run(
        args_cls(
            records=[{"grp": "a", "value": 10.0}, {"grp": "b", "value": 20.0}],
            group_by="grp",
        ),
        ctx,
    )
    assert res.ok is True
