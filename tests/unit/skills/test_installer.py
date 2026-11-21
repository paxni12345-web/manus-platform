"""Unit tests for packages/skills/installer.py."""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.skill import SkillSource
from packages.skills.installer import SkillInstaller, compute_bundle_sha256


def test_installer_verifies_sha256_and_installs_read_only(tmp_path: Path) -> None:
    files = {
        "SKILL.md": b"---\nname: demo-tool\ndescription: Demo skill\n---\n# Demo\n",
        "scripts/helper.py": b"print('ok')\n",
    }
    sha = compute_bundle_sha256(files)
    installer = SkillInstaller(tmp_path)

    with pytest.raises(AppError) as bad_hash:
        installer.install(files, expected_sha256="0" * 64)
    assert bad_hash.value.code == ErrorCode.SKILL_SIGNATURE_INVALID

    res = installer.install(files, expected_sha256=sha, source=SkillSource.user)
    assert res.ok is True
    installed_md = tmp_path / "demo-tool" / "SKILL.md"
    assert installed_md.is_file()
    assert (installed_md.stat().st_mode & 0o222) == 0
