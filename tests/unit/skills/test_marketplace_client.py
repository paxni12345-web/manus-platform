"""Unit tests for packages/skills/marketplace_client.py."""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.contracts.errors import AppError, ErrorCode
from packages.skills.installer import SkillInstaller, compute_bundle_sha256
from packages.skills.marketplace_client import MarketplaceClient, MarketplacePackage
from packages.skills.signing import generate_ed25519_keypair, sign_skill_payload


class _FakeTransport:
    def __init__(self, pkg: MarketplacePackage) -> None:
        self._pkg = pkg

    async def list_packages(self, query: str = "") -> list[MarketplacePackage]:
        return [self._pkg]

    async def fetch_package(
        self, name: str, version: str | None = None
    ) -> MarketplacePackage:
        return self._pkg


@pytest.mark.asyncio
async def test_marketplace_client_verifies_signature_before_install(
    tmp_path: Path,
) -> None:
    priv, pub = generate_ed25519_keypair()
    files = {"SKILL.md": b"---\nname: mkt-skill\ndescription: Signed\n---\n# Signed\n"}
    digest = compute_bundle_sha256(files)
    sig = sign_skill_payload(digest.encode("ascii"), priv)

    valid_pkg = MarketplacePackage(
        name="mkt-skill",
        version="1.0.0",
        description="Signed",
        files=files,
        signer_key_id="official-1",
        signature_b64=sig,
    )
    installer = SkillInstaller(tmp_path)
    client = MarketplaceClient(_FakeTransport(valid_pkg), {"official-1": pub})
    res = await client.download_and_install("mkt-skill", installer)
    assert res.ok is True

    bad_pkg = MarketplacePackage(
        name="mkt-skill",
        version="1.0.0",
        description="Bad sig",
        files=files,
        signer_key_id="official-1",
        signature_b64="AAAA",
    )
    bad_client = MarketplaceClient(_FakeTransport(bad_pkg), {"official-1": pub})
    with pytest.raises(AppError) as exc_info:
        await bad_client.download_and_install("mkt-skill", installer)
    assert exc_info.value.code == ErrorCode.SKILL_SIGNATURE_INVALID
