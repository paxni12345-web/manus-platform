"""Unit tests for packages.skills.authoring.scaffold."""

from __future__ import annotations

from pathlib import Path

from packages.skills.authoring.scaffold import scaffold_skill
from packages.skills.manifest import parse_skill_md
from packages.skills.validator import validate_skill_files


def test_scaffold_skill_passes_validator(tmp_path: Path) -> None:
    skill_dir = scaffold_skill(
        tmp_path,
        "thai-invoice-check",
        "Validate Thai VAT invoice fields and tax IDs accurately.",
        triggers=["thai invoice", "vat invoice"],
        tools=["file_read"],
    )
    assert (skill_dir / "SKILL.md").is_file()
    assert (skill_dir / "run.py").is_file()
    assert (skill_dir / "tests" / "test_thai_invoice_check.py").is_file()

    files = {
        p.relative_to(skill_dir).as_posix(): p.read_bytes()
        for p in skill_dir.rglob("*")
        if p.is_file()
    }
    manifest, _ = parse_skill_md(
        files["SKILL.md"].decode("utf-8"),
        files=sorted(files),
    )
    validate_skill_files(files, manifest)
    assert manifest.name == "thai-invoice-check"
