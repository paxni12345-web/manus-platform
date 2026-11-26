"""Unit tests for marketplace workspace installation service."""

from __future__ import annotations

import pytest

from packages.contracts.marketplace import Listing, ListingStatus, ListingType
from packages.marketplace.install_service import (
    InstallService,
    InstallVerificationError,
    sign_artifact,
)
from packages.marketplace.versions import VersionRegistry


def _setup_service() -> tuple[InstallService, Listing, bytes, str]:
    reg = VersionRegistry()
    key = "test-signing-key-2026"
    payload = b"print('hello marketplace')"
    digest, sig = sign_artifact(payload, key)
    listing = Listing(
        listing_type=ListingType.skill,
        slug="hello-skill",
        title="Hello Skill",
        owner_id="creator-1",
        version="1.0.0",
        status=ListingStatus.published,
        permissions=("files:read",),
    )
    reg.publish_version(
        listing_id=listing.id, version="1.0.0", artifact_hash=digest, signature=sig
    )
    return InstallService(versions=reg, signing_key=key), listing, payload, sig


def test_invalid_signature_rejected() -> None:
    svc, listing, payload, _ = _setup_service()
    with pytest.raises(InstallVerificationError, match="signature"):
        svc.install(
            workspace_id="ws-1",
            listing=listing,
            version="1.0.0",
            artifact_bytes=payload,
            signature="0" * 64,
            approved_permissions=("files:read",),
        )


def test_valid_install_and_uninstall() -> None:
    svc, listing, payload, sig = _setup_service()
    pkg = svc.install(
        workspace_id="ws-1",
        listing=listing,
        version="1.0.0",
        artifact_bytes=payload,
        signature=sig,
        approved_permissions=("files:read",),
    )
    assert pkg.listing_id == listing.id
    assert len(svc.list_installed("ws-1")) == 1
    assert svc.uninstall("ws-1", listing.id) is True
    assert svc.list_installed("ws-1") == []
