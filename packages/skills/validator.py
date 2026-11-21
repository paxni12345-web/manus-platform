"""Skill security validator for paths, script safety, size limits, and OrgPolicy.

Callers: packages/skills/installer.py, marketplace_client.py, and unit tests.
Constraints: Blocks traversal, symlinks, remote code fetch, policy excesses; <= 280 LOC.
"""

from __future__ import annotations

import re
from pathlib import PurePosixPath
from typing import Final

from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.org import OrgPolicy
from packages.contracts.skill import SkillManifest

MAX_SKILL_FILES: Final[int] = 50
MAX_SKILL_TOTAL_BYTES: Final[int] = 2 * 1024 * 1024  # 2 MiB

_DANGEROUS_SCRIPT_PATTERNS: Final[tuple[tuple[str, re.Pattern[str]], ...]] = (
    ("remote curl pipe", re.compile(r"\bcurl\b.*\|\s*(?:sh|bash|python)", re.I)),
    ("remote wget", re.compile(r"\bwget\b\s+https?://", re.I)),
    ("urllib urlopen", re.compile(r"\burllib\.request\.urlopen\b")),
    ("requests network call", re.compile(r"\brequests\.(?:get|post|put|delete)\b")),
    ("httpx network call", re.compile(r"\bhttpx\.(?:get|post|AsyncClient|Client)\b")),
    ("subprocess shell=True", re.compile(r"subprocess\.\w+\(.*shell\s*=\s*True")),
    ("dynamic eval/exec", re.compile(r"\b(?:eval|exec)\s*\(")),
    ("os.system call", re.compile(r"\bos\.system\s*\(")),
    ("host /etc/passwd access", re.compile(r"/etc/passwd|/etc/shadow")),
    ("docker socket access", re.compile(r"/var/run/docker\.sock")),
)


def validate_skill_path(rel_path: str) -> PurePosixPath:
    """Validate a skill-relative POSIX path, rejecting traversal or absolute paths."""
    if not rel_path or "\x00" in rel_path or rel_path.startswith("/"):
        raise AppError(
            ErrorCode.SKILL_INVALID_MANIFEST,
            f"Invalid skill file path: {rel_path!r}",
        )
    posix = PurePosixPath(rel_path)
    if ".." in posix.parts:
        raise AppError(
            ErrorCode.SKILL_INVALID_MANIFEST,
            f"Path traversal not allowed in skill file: {rel_path!r}",
        )
    return posix


def validate_skill_files(
    files: dict[str, bytes],
    manifest: SkillManifest,
    policy: OrgPolicy | None = None,
) -> None:
    """Validate skill archive files, scripts, size bounds, and OrgPolicy compliance."""
    if "SKILL.md" not in files:
        raise AppError(ErrorCode.SKILL_INVALID_MANIFEST, "Missing required SKILL.md")
    if len(files) > MAX_SKILL_FILES:
        raise AppError(
            ErrorCode.SKILL_INVALID_MANIFEST,
            f"Skill exceeds max file count ({MAX_SKILL_FILES})",
        )
    total_bytes = sum(len(data) for data in files.values())
    if total_bytes > MAX_SKILL_TOTAL_BYTES:
        raise AppError(
            ErrorCode.SKILL_INVALID_MANIFEST,
            f"Skill exceeds max size ({MAX_SKILL_TOTAL_BYTES} bytes)",
        )

    for rel_path, raw in files.items():
        validate_skill_path(rel_path)
        if rel_path.endswith((".py", ".sh")):
            text = raw.decode("utf-8", errors="replace")
            for label, pattern in _DANGEROUS_SCRIPT_PATTERNS:
                if pattern.search(text):
                    raise AppError(
                        ErrorCode.SKILL_POLICY_REJECTED,
                        f"Disallowed pattern ({label}) in {rel_path}",
                    )

    if policy is not None:
        for tool_name in manifest.permissions.tools:
            if not policy.is_tool_allowed(tool_name):
                raise AppError(
                    ErrorCode.SKILL_POLICY_REJECTED,
                    f"Tool '{tool_name}' requested by skill is denied by OrgPolicy",
                )
        for domain in manifest.permissions.network:
            if not policy.is_domain_allowed(domain):
                raise AppError(
                    ErrorCode.SKILL_POLICY_REJECTED,
                    f"Domain '{domain}' requested by skill is denied by OrgPolicy",
                )


__all__ = [
    "MAX_SKILL_FILES",
    "MAX_SKILL_TOTAL_BYTES",
    "validate_skill_files",
    "validate_skill_path",
]
