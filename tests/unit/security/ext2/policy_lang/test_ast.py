"""Unit tests for policy_lang AST round-trip serialization."""

from __future__ import annotations

from packages.security.ext2.policy_lang.ast import program_to_source
from packages.security.ext2.policy_lang.parser import parse_policy


def test_ast_round_trip_preserves_structure() -> None:
    src = "\n".join(
        [
            "default deny",
            (
                'rule r1: ask tool send_email when (tainted("untrusted_web") '
                'and not domain_in("corp.local")) reason "Check email"'
            ),
            'rule r2: allow tool file_read when role_is("admin")',
        ]
    )
    prog1 = parse_policy(src)
    reserialized = program_to_source(prog1)
    prog2 = parse_policy(reserialized)

    assert prog2.default_action == prog1.default_action
    assert len(prog2.rules) == len(prog1.rules)
    for r1, r2 in zip(prog1.rules, prog2.rules, strict=True):
        assert r1.id == r2.id
        assert r1.action == r2.action
        assert r1.tool_pattern == r2.tool_pattern
        assert r1.condition == r2.condition
        assert r1.reason == r2.reason
