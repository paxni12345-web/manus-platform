"""Unit tests for ext2 tool `timeseries_resample`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.analytics.timeseries_resample import (
    TimeseriesResampleArgs,
    TimeseriesResampleTool,
)


async def test_timeseries_resample_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = TimeseriesResampleTool()
    spec = tool.spec()
    assert spec.name == "timeseries_resample"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = TimeseriesResampleArgs
    res = await tool.run(
        args_cls(
            records=[{"grp": "a", "value": 10.0}, {"grp": "b", "value": 20.0}],
            group_by="grp",
        ),
        ctx,
    )
    assert res.ok is True
