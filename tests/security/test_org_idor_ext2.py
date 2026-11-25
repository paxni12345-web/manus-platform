"""Security tests: cross-org IDOR isolation for ext2 channel & connector registries.

Target: ChannelRegistry org config isolation, IdentityLinker org scoping.
Constraints: Pure offline; <= 95 LOC.
"""

from __future__ import annotations

from packages.channels.identity_linking import IdentityLinker
from packages.channels.registry import ChannelRegistry
from packages.contracts.channels import ChannelConfig, ChannelKind, GroupPolicyMode


def test_org_channel_config_isolation() -> None:
    """Org A channel config and allowlist never leak into Org B."""
    registry = ChannelRegistry()
    registry.set_org_config(
        ChannelConfig(
            org_id="org-a",
            channel=ChannelKind.line_oa,
            credentials_ref="vault://org-a/line",
            group_policy=GroupPolicyMode.allowlist,
            allowed_users=["U-ORG-A"],
        )
    )
    registry.set_org_config(
        ChannelConfig(
            org_id="org-b",
            channel=ChannelKind.line_oa,
            credentials_ref="vault://org-b/line",
            group_policy=GroupPolicyMode.mention_only,
            allowed_users=["U-ORG-B"],
        )
    )

    cfg_a = registry.get_org_config("org-a", ChannelKind.line_oa)
    cfg_b = registry.get_org_config("org-b", ChannelKind.line_oa)
    assert cfg_a is not None and cfg_b is not None
    assert "U-ORG-B" not in cfg_a.allowed_users
    assert "U-ORG-A" not in cfg_b.allowed_users
    assert registry.get_org_config("org-c", ChannelKind.line_oa) is None


def test_identity_linker_preserves_user_isolation() -> None:
    """Linked identities resolve strictly to their own user_id."""
    linker = IdentityLinker()
    c_a = linker.issue_code(user_id="u1", channel=ChannelKind.line_oa)
    id_a = linker.redeem_code(
        code=c_a.code, channel=ChannelKind.line_oa, external_user="ext-1"
    )
    assert id_a.user_id == "u1"
    assert linker.resolve_user(ChannelKind.line_oa, "ext-1") == "u1"
