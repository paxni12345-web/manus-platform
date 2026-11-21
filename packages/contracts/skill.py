"""Skill manifest, permissions, source enum, and installation result contracts.

Callers: packages/skills, db skill_repo, API skills router, and agent_core.
Constraints: name must be kebab-case; description <= 500 chars; sha256 64-hex.
"""

from __future__ import annotations

import re
from enum import StrEnum
from typing import Final

from pydantic import BaseModel, Field, field_validator

_KEBAB_CASE_RE: Final[re.Pattern[str]] = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
_SHA256_RE: Final[re.Pattern[str]] = re.compile(r"^[0-9a-fA-F]{64}$")


class SkillSource(StrEnum):
    """Origin classification of an installed skill."""

    builtin = "builtin"
    user = "user"
    org = "org"
    marketplace = "marketplace"


class SkillPermissions(BaseModel):
    """Declared capability requirements for a skill (empty means none needed)."""

    tools: list[str] = Field(default_factory=list)
    network: list[str] = Field(default_factory=list)
    connectors: list[str] = Field(default_factory=list)


class SkillManifest(BaseModel):
    """Validated metadata and integrity digest for a progressive-disclosure skill."""

    name: str = Field(min_length=1, max_length=64)
    description: str = Field(min_length=1, max_length=500)
    version: str = Field(default="1.0.0", min_length=1, max_length=32)
    triggers: list[str] = Field(default_factory=list)
    permissions: SkillPermissions = Field(default_factory=SkillPermissions)
    files: list[str] = Field(default_factory=list)
    sha256: str

    @field_validator("name")
    @classmethod
    def _validate_kebab_name(cls, value: str) -> str:
        if not _KEBAB_CASE_RE.fullmatch(value):
            raise ValueError(f"Skill name must be kebab-case, got {value!r}")
        return value

    @field_validator("sha256")
    @classmethod
    def _validate_sha256(cls, value: str) -> str:
        if not _SHA256_RE.fullmatch(value):
            raise ValueError("sha256 must be a 64-character hexadecimal string")
        return value.lower()


class SkillInstallResult(BaseModel):
    """Result returned after installing or updating a skill."""

    ok: bool
    name: str = Field(min_length=1)
    version: str = Field(min_length=1)
    source: SkillSource
    sha256: str
    message: str = ""


__all__ = [
    "SkillInstallResult",
    "SkillManifest",
    "SkillPermissions",
    "SkillSource",
]
