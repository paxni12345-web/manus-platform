"""Unit tests for organization outbound egress domain allowlist."""

from __future__ import annotations

import pytest

from packages.enterprise.network import (
    EgressBlockedError,
    OrgEgressEnforcer,
    OrgEgressPolicy,
)


def _make_enforcer() -> OrgEgressEnforcer:
    enforcer = OrgEgressEnforcer()
    enforcer.set_policy(
        OrgEgressPolicy(
            org_id="org-1",
            allowed_domains=["api.github.com", "*.slack.com", "example.org"],
            blocked_domains=["evil.example.org"],
            allow_subdomains=True,
        )
    )
    return enforcer


def test_allows_listed_domains_and_subdomains() -> None:
    enforcer = _make_enforcer()
    assert enforcer.enforce("org-1", "https://api.github.com/repos").allowed is True
    assert enforcer.enforce("org-1", "hooks.slack.com").allowed is True
    assert enforcer.enforce("org-1", "sub.example.org").allowed is True


def test_blocks_unlisted_and_explicitly_blocked_domains() -> None:
    enforcer = _make_enforcer()
    with pytest.raises(
        EgressBlockedError, match="not in organization egress allowlist"
    ):
        enforcer.enforce("org-1", "https://pastebin.com/raw/123")
    with pytest.raises(EgressBlockedError, match="blocked domain rule"):
        enforcer.enforce("org-1", "https://evil.example.org/payload")


def test_blocks_private_ip_literals() -> None:
    enforcer = _make_enforcer()
    with pytest.raises(EgressBlockedError, match="private or reserved IP"):
        enforcer.enforce("org-1", "http://169.254.169.254/latest/meta-data")
    with pytest.raises(EgressBlockedError, match="private or reserved IP"):
        enforcer.enforce("org-1", "http://127.0.0.1:8080/admin")
