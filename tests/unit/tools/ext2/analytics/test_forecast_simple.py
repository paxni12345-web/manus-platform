"""Unit tests for ext2 tool `forecast_simple`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.analytics.forecast_simple import (
    ForecastSimpleArgs,
    ForecastSimpleTool,
)


async def test_forecast_simple_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = ForecastSimpleTool()
    spec = tool.spec()
    assert spec.name == "forecast_simple"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = ForecastSimpleArgs
    res = await tool.run(
        args_cls(
            records=[{"grp": "a", "value": 10.0}, {"grp": "b", "value": 20.0}],
            group_by="grp",
        ),
        ctx,
    )
    assert res.ok is True
