"""Unit tests for packages/skills/sandbox_sync.py."""

from __future__ import annotations

import shutil
from pathlib import Path

from packages.contracts.skill import SkillSource
from packages.skills.sandbox_sync import SkillSandboxSync, SyncedSkillBundle


def test_sandbox_sync_restores_missing_skills(tmp_path: Path) -> None:
    skills_dir = tmp_path / ".skills"
    bundle = SyncedSkillBundle(
        name="csv-helper",
        source=SkillSource.user,
        files={"SKILL.md": b"---\nname: csv-helper\ndescription: CSV\n---\n# CSV\n"},
    )
    syncer = SkillSandboxSync(skills_dir)

    assert syncer.sync([bundle]) == ["csv-helper"]
    assert (skills_dir / "csv-helper" / "SKILL.md").is_file()

    # Simulate sandbox restore losing .skills directory
    for p in skills_dir.rglob("*"):
        if p.is_file():
            p.chmod(0o644)
    shutil.rmtree(skills_dir)

    assert syncer.sync([bundle]) == ["csv-helper"]
    assert (skills_dir / "csv-helper" / "SKILL.md").is_file()
