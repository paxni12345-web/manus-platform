"""SKILL.md YAML frontmatter parser and manifest validator.

Callers: packages/skills/loader.py, installer.py, validator.py, and unit tests.
Constraints: Enforces kebab-case name, description <= 500 chars, valid YAML; <= 280 LOC.
"""

from __future__ import annotations

import hashlib
import re
from typing import Any

import yaml

from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.skill import SkillManifest, SkillPermissions

_FRONTMATTER_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*\n?(.*)\Z", re.DOTALL)


def parse_skill_md(
    content: str,
    *,
    files: list[str] | None = None,
    sha256: str | None = None,
) -> tuple[SkillManifest, str]:
    """Parse SKILL.md into (SkillManifest, body) or raise SKILL_INVALID_MANIFEST."""
    match = _FRONTMATTER_RE.match(content)
    if match is None:
        raise AppError(
            ErrorCode.SKILL_INVALID_MANIFEST,
            "SKILL.md must start with YAML frontmatter delimited by '---'",
        )
    raw_yaml, body = match.group(1), match.group(2).strip()
    try:
        parsed: Any = yaml.safe_load(raw_yaml)
    except yaml.YAMLError as exc:
        raise AppError(
            ErrorCode.SKILL_INVALID_MANIFEST,
            f"Malformed YAML frontmatter: {exc}",
        ) from exc
    if not isinstance(parsed, dict):
        raise AppError(
            ErrorCode.SKILL_INVALID_MANIFEST,
            "SKILL.md frontmatter must be a YAML mapping",
        )

    digest = sha256 or hashlib.sha256(content.encode("utf-8")).hexdigest()
    perms_raw = parsed.get("permissions") or {}
    if not isinstance(perms_raw, dict):
        raise AppError(
            ErrorCode.SKILL_INVALID_MANIFEST,
            "permissions must be a mapping",
        )
    try:
        permissions = SkillPermissions.model_validate(perms_raw)
        manifest = SkillManifest(
            name=str(parsed.get("name", "")),
            description=str(parsed.get("description", "")),
            version=str(parsed.get("version", "1.0.0")),
            triggers=[str(t) for t in (parsed.get("triggers") or [])],
            permissions=permissions,
            files=list(files or parsed.get("files") or ["SKILL.md"]),
            sha256=digest,
        )
    except Exception as exc:
        raise AppError(
            ErrorCode.SKILL_INVALID_MANIFEST,
            f"Invalid skill manifest: {exc}",
        ) from exc
    return manifest, body


__all__ = ["parse_skill_md"]
