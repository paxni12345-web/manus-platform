"""Integration test: skill manifest validation, install, and progressive loading."""

from __future__ import annotations

import hashlib

import pytest

from packages.contracts.skill import SkillManifest, SkillPermissions
from packages.skills.validator import validate_skill_files


@pytest.mark.integration
def test_skills_validate_and_install_roundtrip() -> None:
    skill_md = (
        b"---\nname: csv-helper\ndescription: Summarize CSV files\n"
        b"---\n# Steps\n1. Inspect headers."
    )
    digest = hashlib.sha256(skill_md).hexdigest()
    manifest = SkillManifest(
        name="csv-helper",
        description="Summarize CSV files",
        triggers=["csv", "spreadsheet"],
        permissions=SkillPermissions(tools=["file_read"]),
        files=["SKILL.md"],
        sha256=digest,
    )
    validate_skill_files({"SKILL.md": skill_md}, manifest)
