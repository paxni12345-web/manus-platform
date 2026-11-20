"""Unit tests for evals/graders/file_exists.py."""

from __future__ import annotations

from pathlib import Path

from evals.grader_base import EvalTargetContext
from evals.graders.file_exists import FileExistsGrader


async def test_file_exists_single_and_non_empty(tmp_path: Path) -> None:
    """Passes for populated file and fails when file is empty or missing."""
    grader = FileExistsGrader()
    (tmp_path / "primes.txt").write_text("2\n3\n", encoding="utf-8")
    (tmp_path / "empty.txt").write_text("", encoding="utf-8")
    ctx = EvalTargetContext(task_id="T01", workspace_dir=tmp_path)

    ok = await grader.grade(ctx, {"path": "primes.txt", "non_empty": True})
    assert ok.passed is True
    assert ok.score == 1.0

    empty_res = await grader.grade(ctx, {"path": "empty.txt", "non_empty": True})
    assert empty_res.passed is False
    assert empty_res.score == 0.0

    missing = await grader.grade(ctx, {"path": "absent.txt"})
    assert missing.passed is False


async def test_file_exists_multiple_paths_and_glob_exact_count(tmp_path: Path) -> None:
    """Supports `paths` list with partial score and `glob` with `exact_count`."""
    grader = FileExistsGrader()
    (tmp_path / "chart.png").write_bytes(b"\x89PNG\r\n")
    ctx = EvalTargetContext(task_id="T02", workspace_dir=tmp_path)

    partial = await grader.grade(
        ctx, {"paths": ["chart.png", "summary.md"], "non_empty": True}
    )
    assert partial.passed is False
    assert partial.score == 0.5
    assert partial.details["missing"] == ["summary.md"]

    out_dir = tmp_path / "images_out"
    out_dir.mkdir()
    for i in range(10):
        (out_dir / f"img_{i}.webp").write_bytes(b"RIFFwebp")

    glob_ok = await grader.grade(ctx, {"glob": "images_out/*.webp", "exact_count": 10})
    assert glob_ok.passed is True
    assert glob_ok.score == 1.0

    glob_bad = await grader.grade(ctx, {"glob": "images_out/*.webp", "exact_count": 12})
    assert glob_bad.passed is False
