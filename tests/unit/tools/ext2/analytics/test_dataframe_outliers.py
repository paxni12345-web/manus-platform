"""Unit tests for ext2 tool `dataframe_outliers`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.analytics.dataframe_outliers import (
    DataframeOutliersArgs,
    DataframeOutliersTool,
)


async def test_dataframe_outliers_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = DataframeOutliersTool()
    spec = tool.spec()
    assert spec.name == "dataframe_outliers"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = DataframeOutliersArgs
    res = await tool.run(
        args_cls(
            records=[{"grp": "a", "value": 10.0}, {"grp": "b", "value": 20.0}],
            group_by="grp",
        ),
        ctx,
    )
    assert res.ok is True
