"""Unit tests for ext2 tool `similarity_score`."""

from __future__ import annotations

from pathlib import Path

from packages.tools.base import ToolContext
from packages.tools.ext2.text.similarity_score import (
    SimilarityScoreArgs,
    SimilarityScoreTool,
)


async def test_similarity_score_spec_and_execute(tmp_path: Path) -> None:
    """Verify ToolSpec metadata and deterministic execution."""
    tool = SimilarityScoreTool()
    spec = tool.spec()
    assert spec.name == "similarity_score"
    assert spec.description

    ctx = ToolContext(task_id="task_test", workspace_dir=tmp_path)
    args_cls = SimilarityScoreArgs
    res = await tool.run(args_cls(text='{"a": 1}', secondary_text='{"a": 2}'), ctx)
    assert res.ok is True
