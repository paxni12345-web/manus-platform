"""Unit tests for listing version management, withdrawal, and advisories."""

from __future__ import annotations

import pytest

from packages.marketplace.versions import VersionError, VersionRegistry


def test_withdrawn_version_blocks_install_and_notifies_installers() -> None:
    reg = VersionRegistry()
    reg.publish_version(
        listing_id="lst-1",
        version="1.0.0",
        artifact_hash="a" * 32,
        signature="sig-100",
    )
    reg.publish_version(
        listing_id="lst-1",
        version="1.1.0",
        artifact_hash="b" * 32,
        signature="sig-110",
    )
    reg.register_install("lst-1", "1.1.0", "ws-alpha")
    reg.register_install("lst-1", "1.1.0", "ws-beta")

    withdrawn, notices = reg.withdraw_version(
        listing_id="lst-1",
        version="1.1.0",
        reason="CVE-2026-0001 SSRF vulnerability",
        advisory="Upgrade immediately from 1.1.0 due to SSRF.",
    )
    assert withdrawn.withdrawn is True
    assert {n.workspace_id for n in notices} == {"ws-alpha", "ws-beta"}
    assert len(reg.notices_for_workspace("ws-alpha")) == 1

    with pytest.raises(VersionError):
        reg.register_install("lst-1", "1.1.0", "ws-gamma")

    active = reg.active_version("lst-1")
    assert active is not None
    assert active.version == "1.0.0"


def test_rollback_rejects_withdrawn_target() -> None:
    reg = VersionRegistry()
    reg.publish_version(
        listing_id="lst-2", version="1.0.0", artifact_hash="c" * 32, signature="s1"
    )
    reg.publish_version(
        listing_id="lst-2", version="2.0.0", artifact_hash="d" * 32, signature="s2"
    )
    reg.withdraw_version(listing_id="lst-2", version="1.0.0", reason="Deprecated")

    with pytest.raises(VersionError):
        reg.rollback("lst-2", "1.0.0")
