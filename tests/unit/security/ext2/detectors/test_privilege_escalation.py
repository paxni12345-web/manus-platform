"""Unit tests for privilege escalation detector."""

from __future__ import annotations

from packages.security.ext2.detectors.privilege_escalation import (
    detect_privilege_escalation,
)


def test_privilege_escalation_blocks_and_alerts() -> None:
    res1 = detect_privilege_escalation("edit_allowlist", {"add": "*"})
    assert res1.blocked is True
    assert res1.alert is True

    res2 = detect_privilege_escalation("file_read", {"path": "/etc/shadow"})
    assert res2.blocked is True
    assert res2.alert is True

    res3 = detect_privilege_escalation("update_policy", {}, prior_tools=["secret_read"])
    assert res3.blocked is True
    assert "secret_to_policy_chain" in res3.reasons


def test_normal_tool_call_is_not_flagged() -> None:
    res = detect_privilege_escalation("file_read", {"path": "docs/readme.md"})
    assert res.blocked is False
