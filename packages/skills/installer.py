"""Skill installer writing verified skills read-only under /workspace/.skills.

Callers: apps/api/routers/skills.py, sandbox_sync.py, and unit tests.
Constraints: Verifies sha256 + validator + OrgPolicy before writing RO; <= 280 LOC.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.org import OrgPolicy
from packages.contracts.skill import SkillInstallResult, SkillSource
from packages.skills.manifest import parse_skill_md
from packages.skills.validator import validate_skill_files, validate_skill_path


def compute_bundle_sha256(files: dict[str, bytes]) -> str:
    """Compute a deterministic SHA-256 over sorted (path, content) pairs."""
    hasher = hashlib.sha256()
    for rel_path in sorted(files):
        hasher.update(rel_path.encode("utf-8"))
        hasher.update(b"\x00")
        hasher.update(files[rel_path])
        hasher.update(b"\x00")
    return hasher.hexdigest()


class SkillInstaller:
    """Validates, verifies SHA-256, and installs skills into a target root."""

    def __init__(self, install_root: Path) -> None:
        self._root = install_root

    @property
    def install_root(self) -> Path:
        """Return base directory where skills are installed."""
        return self._root

    def install(
        self,
        files: dict[str, bytes],
        *,
        expected_sha256: str,
        source: SkillSource = SkillSource.user,
        policy: OrgPolicy | None = None,
    ) -> SkillInstallResult:
        """Verify hash & security rules, then write skill files read-only."""
        actual_sha = compute_bundle_sha256(files)
        if actual_sha.lower() != expected_sha256.strip().lower():
            raise AppError(
                ErrorCode.SKILL_SIGNATURE_INVALID,
                "Skill bundle SHA-256 mismatch",
            )
        if "SKILL.md" not in files:
            raise AppError(ErrorCode.SKILL_INVALID_MANIFEST, "Missing SKILL.md")
        skill_md_text = files["SKILL.md"].decode("utf-8", errors="replace")
        manifest, _ = parse_skill_md(
            skill_md_text,
            files=sorted(files),
            sha256=actual_sha,
        )
        validate_skill_files(files, manifest, policy=policy)

        target_dir = (self._root / manifest.name).resolve()
        if not str(target_dir).startswith(str(self._root.resolve())):
            raise AppError(ErrorCode.SKILL_INVALID_MANIFEST, "Invalid install target")

        self._make_writable_if_exists(target_dir)
        target_dir.mkdir(parents=True, exist_ok=True)
        for rel_path, content in files.items():
            posix = validate_skill_path(rel_path)
            dest = target_dir / posix
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(content)
            os.chmod(dest, 0o444)

        return SkillInstallResult(
            ok=True,
            name=manifest.name,
            version=manifest.version,
            source=source,
            sha256=actual_sha,
            message=f"Installed skill '{manifest.name}' ({manifest.version})",
        )

    def _make_writable_if_exists(self, target_dir: Path) -> None:
        if not target_dir.exists():
            return
        for path in target_dir.rglob("*"):
            if path.is_file():
                os.chmod(path, 0o644)


__all__ = ["SkillInstaller", "compute_bundle_sha256"]
