"""Unit tests for policy_lang parser including line/column error reporting."""

from __future__ import annotations

import pytest

from packages.contracts.security_ext2 import PolicyAction
from packages.security.ext2.policy_lang.parser import PolicySyntaxError, parse_policy


def test_parse_valid_policy() -> None:
    prog = parse_policy(
        "default ask\n# comment\n"
        'rule r1: deny tool bash when tainted() reason "No tainted bash"'
    )
    assert prog.default_action == PolicyAction.ask
    assert len(prog.rules) == 1
    assert prog.rules[0].id == "r1"
    assert prog.rules[0].action == PolicyAction.deny


def test_syntax_error_reports_line_and_column() -> None:
    bad_src = "default ask\nrule r1: maybe tool bash"
    with pytest.raises(PolicySyntaxError) as exc_info:
        parse_policy(bad_src)
    assert exc_info.value.line == 2
    assert exc_info.value.column == 10
