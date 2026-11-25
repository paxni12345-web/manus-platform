"""Unit tests for packages.skills.catalog.index_builder."""

from __future__ import annotations

from pathlib import Path

from packages.skills.authoring.scaffold import scaffold_skill
from packages.skills.catalog.index_builder import build_skill_index


def test_build_skill_index_matches_directory_structure(tmp_path: Path) -> None:
    finance_dir = tmp_path / "finance"
    finance_dir.mkdir()
    scaffold_skill(
        finance_dir,
        "vat-calc",
        "Calculate Thai VAT 7% and withholding tax amounts.",
        triggers=["vat", "withholding tax"],
        tools=["python_exec"],
    )
    entries = build_skill_index(tmp_path)
    assert len(entries) == 1
    assert entries[0].name == "vat-calc"
    assert entries[0].category == "finance"
    assert entries[0].permissions.tools == ["python_exec"]
    assert entries[0].rel_path == "finance/vat-calc"
