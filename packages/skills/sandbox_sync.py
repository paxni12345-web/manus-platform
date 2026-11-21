"""Sandbox skill synchronizer for task start and snapshot/restore recovery.

Callers: apps/worker/runtime_factory.py, recovery.py, and unit tests.
Constraints: Syncs selected skills to /workspace/.skills/ and restores missing ones.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from packages.contracts.org import OrgPolicy
from packages.contracts.skill import SkillSource
from packages.skills.installer import SkillInstaller, compute_bundle_sha256


@dataclass(slots=True)
class SyncedSkillBundle:
    """In-memory skill bundle tracked for sandbox start and restore."""

    name: str
    source: SkillSource
    files: dict[str, bytes]
    sha256: str = field(init=False)

    def __post_init__(self) -> None:
        self.sha256 = compute_bundle_sha256(self.files)


class SkillSandboxSync:
    """Keeps selected skills synchronized inside a sandbox's .skills directory."""

    def __init__(self, sandbox_skills_dir: Path) -> None:
        self._dir = sandbox_skills_dir
        self._installer = SkillInstaller(sandbox_skills_dir)

    def sync(
        self,
        bundles: list[SyncedSkillBundle],
        *,
        policy: OrgPolicy | None = None,
    ) -> list[str]:
        """Install or restore all selected skill bundles into sandbox_skills_dir."""
        synced: list[str] = []
        for bundle in bundles:
            skill_dir = self._dir / bundle.name
            if (skill_dir / "SKILL.md").is_file():
                synced.append(bundle.name)
                continue
            self._installer.install(
                bundle.files,
                expected_sha256=bundle.sha256,
                source=bundle.source,
                policy=policy,
            )
            synced.append(bundle.name)
        return synced


__all__ = ["SkillSandboxSync", "SyncedSkillBundle"]
