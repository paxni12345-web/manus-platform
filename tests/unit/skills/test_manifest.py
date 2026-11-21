"""Unit tests for packages/skills/manifest.py."""

from __future__ import annotations

import pytest

from packages.contracts.errors import AppError, ErrorCode
from packages.skills.manifest import parse_skill_md


def test_parse_valid_skill_md() -> None:
    content = (
        "---\n"
        "name: csv-audit\n"
        "description: Audit CSV datasets cleanly\n"
        "triggers: [csv, audit]\n"
        "permissions:\n"
        "  tools: [file_read]\n"
        "---\n"
        "# Instructions\nStep 1\n"
    )
    manifest, body = parse_skill_md(content)
    assert manifest.name == "csv-audit"
    assert manifest.permissions.tools == ["file_read"]
    assert "Step 1" in body


@pytest.mark.parametrize(
    "bad_md",
    [
        "# No frontmatter",
        "---\nname: BadName\ndescription: oops\n---\nbody",
        "---\nname: valid-name\ndescription: [unclosed\n---\nbody",
        f"---\nname: valid-name\ndescription: {'x' * 501}\n---\nbody",
    ],
)
def test_parse_invalid_skill_md_raises(bad_md: str) -> None:
    with pytest.raises(AppError) as exc_info:
        parse_skill_md(bad_md)
    assert exc_info.value.code == ErrorCode.SKILL_INVALID_MANIFEST
