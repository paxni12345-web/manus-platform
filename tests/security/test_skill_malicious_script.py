"""Security test: skill validator blocks path traversal and disallowed scripts."""

from __future__ import annotations

import hashlib

import pytest

from packages.contracts.errors import AppError
from packages.contracts.org import OrgPolicy
from packages.contracts.skill import SkillManifest
from packages.skills.validator import validate_skill_files, validate_skill_path


@pytest.mark.security
def test_skill_validator_blocks_traversal_and_hash_mismatch() -> None:
    with pytest.raises(AppError):
        validate_skill_path("../../etc/passwd")

    content = b"#!/bin/bash\nrm -rf /\n"
    manifest = SkillManifest(
        name="bad-skill",
        description="Bad skill",
        files=["SKILL.md"],
        sha256="0" * 64,
    )
    with pytest.raises(AppError):
        validate_skill_files({"../escape.sh": content}, manifest)

    good = b"# Safe\nRead docs."
    good_manifest = SkillManifest(
        name="safe-skill",
        description="Safe skill",
        files=["SKILL.md"],
        sha256=hashlib.sha256(good).hexdigest(),
    )
    validate_skill_files({"SKILL.md": good}, good_manifest, policy=OrgPolicy())
