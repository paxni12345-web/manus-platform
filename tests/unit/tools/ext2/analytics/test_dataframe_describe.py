"""Unit tests for ext2 tool `dataframe_describe`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.analytics.dataframe_describe import (
    DataframeDescribeArgs,
    DataframeDescribeTool,
)


async def test_dataframe_describe_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = DataframeDescribeTool()
    spec = tool.spec()
    assert spec.name == "dataframe_describe"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = DataframeDescribeArgs
    res = await tool.run(
        args_cls(
            records=[{"grp": "a", "value": 10.0}, {"grp": "b", "value": 20.0}],
            group_by="grp",
        ),
        ctx,
    )
    assert res.ok is True
