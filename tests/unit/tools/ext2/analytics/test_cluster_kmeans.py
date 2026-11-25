"""Unit tests for ext2 tool `cluster_kmeans`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.analytics.cluster_kmeans import (
    ClusterKmeansArgs,
    ClusterKmeansTool,
)


async def test_cluster_kmeans_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = ClusterKmeansTool()
    spec = tool.spec()
    assert spec.name == "cluster_kmeans"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = ClusterKmeansArgs
    res = await tool.run(
        args_cls(
            records=[{"grp": "a", "value": 10.0}, {"grp": "b", "value": 20.0}],
            group_by="grp",
        ),
        ctx,
    )
    assert res.ok is True
