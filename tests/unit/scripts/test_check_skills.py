"""Unit tests for scripts.check_skills."""

from __future__ import annotations

from pathlib import Path

from packages.skills.authoring.scaffold import scaffold_skill
from scripts.check_skills import check_skills, main


def test_check_skills_passes_valid_skills(tmp_path: Path) -> None:
    scaffold_skill(
        tmp_path,
        "valid-skill-one",
        "Summarize structured JSON logs into concise bullet reports.",
    )
    report = check_skills(tmp_path)
    assert report.ok is True
    assert report.checked == 1
    assert main(["--root", str(tmp_path)]) == 0


def test_check_skills_fails_on_duplicate_names_and_bad_lint(tmp_path: Path) -> None:
    dir_a = tmp_path / "a"
    dir_b = tmp_path / "b"
    dir_a.mkdir()
    dir_b.mkdir()

    scaffold_skill(
        dir_a,
        "dup-skill",
        "First valid skill description with enough detail.",
    )
    scaffold_skill(
        dir_b,
        "dup-skill",
        "Second valid skill description with enough detail.",
    )

    bad = tmp_path / "bad-skill"
    bad.mkdir()
    (bad / "SKILL.md").write_text(
        "---\nname: bad-skill\ndescription: todo\n---\n",
        encoding="utf-8",
    )

    report = check_skills(tmp_path)
    assert report.ok is False
    assert any("duplicate skill name" in f for f in report.failures)
    assert any("VAGUE_DESCRIPTION" in f for f in report.failures)
    assert main(["--root", str(tmp_path)]) == 1
