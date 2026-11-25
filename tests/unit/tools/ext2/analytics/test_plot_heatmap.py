"""Unit tests for ext2 tool `plot_heatmap`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.analytics.plot_heatmap import PlotHeatmapArgs, PlotHeatmapTool


async def test_plot_heatmap_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = PlotHeatmapTool()
    spec = tool.spec()
    assert spec.name == "plot_heatmap"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = PlotHeatmapArgs
    res = await tool.run(
        args_cls(
            records=[{"grp": "a", "value": 10.0}, {"grp": "b", "value": 20.0}],
            group_by="grp",
        ),
        ctx,
    )
    assert res.ok is True
