"""Unit tests for supply-chain hash-and-publisher allowlist."""

from __future__ import annotations

from packages.security.ext2.supply_chain.allowlist import (
    AllowedArtifact,
    SupplyChainAllowlist,
)


def test_changed_hash_requires_reapproval() -> None:
    allowlist = SupplyChainAllowlist()
    allowlist.register(
        AllowedArtifact(name="mcp-github", publisher="acme", sha256="sha256:1111")
    )

    ok, reason = allowlist.verify("mcp-github", "acme", "sha256:1111")
    assert ok is True
    assert reason == "approved"

    ok_changed, reason_changed = allowlist.verify("mcp-github", "acme", "sha256:2222")
    assert ok_changed is False
    assert reason_changed == "hash_changed_reapproval_required"
