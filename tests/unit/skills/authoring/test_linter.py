"""Unit tests for packages.skills.authoring.linter."""

from __future__ import annotations

from pathlib import Path

from packages.skills.authoring.linter import lint_skill
from packages.skills.authoring.scaffold import scaffold_skill


def test_linter_accepts_clean_scaffolded_skill(tmp_path: Path) -> None:
    skill_dir = scaffold_skill(
        tmp_path,
        "clean-skill",
        "Analyze CSV datasets and summarize key statistical anomalies.",
    )
    report = lint_skill(skill_dir)
    assert report.ok is True
    assert report.issues == []


def test_linter_catches_vague_description_excessive_perms_and_broken_link(
    tmp_path: Path,
) -> None:
    skill_dir = tmp_path / "bad-skill"
    skill_dir.mkdir()
    (skill_dir / "SKILL.md").write_text(
        "---\n"
        "name: bad-skill\n"
        "description: todo\n"
        "permissions:\n"
        "  tools: ['*']\n"
        "---\n\n"
        "See [missing](docs/missing.md) for details.\n",
        encoding="utf-8",
    )
    report = lint_skill(skill_dir)
    assert report.ok is False
    codes = {issue.code for issue in report.issues}
    assert "VAGUE_DESCRIPTION" in codes
    assert "EXCESSIVE_PERMISSIONS" in codes
    assert "BROKEN_LINK" in codes
