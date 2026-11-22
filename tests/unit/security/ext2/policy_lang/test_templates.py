"""Unit tests for built-in safe policy templates."""

from __future__ import annotations

from packages.security.ext2.policy_lang.linter import lint_policy
from packages.security.ext2.policy_lang.parser import parse_policy
from packages.security.ext2.policy_lang.templates import POLICY_TEMPLATES, get_template


def test_all_templates_parse_and_pass_linter() -> None:
    assert set(POLICY_TEMPLATES.keys()) == {"shop", "finance", "support", "education"}
    for name in POLICY_TEMPLATES:
        src = get_template(name)
        prog = parse_policy(src)
        findings = lint_policy(prog)
        assert findings == [], f"Template '{name}' had lint findings: {findings}"
