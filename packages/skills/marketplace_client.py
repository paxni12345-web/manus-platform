"""Marketplace client for fetching and signature-verifying remote skills.

Callers: apps/api/routers/skills.py and unit tests.
Constraints: Always verifies Ed25519 signature + SHA-256 before returning; <= 280 LOC.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from packages.contracts.org import OrgPolicy
from packages.contracts.skill import SkillInstallResult, SkillSource
from packages.skills.installer import SkillInstaller, compute_bundle_sha256
from packages.skills.signing import verify_skill_signature


@dataclass(frozen=True, slots=True)
class MarketplacePackage:
    """Signed skill package returned by a marketplace registry."""

    name: str
    version: str
    description: str
    files: dict[str, bytes]
    signer_key_id: str
    signature_b64: str


class MarketplaceTransport(Protocol):
    """Transport abstraction for listing and downloading marketplace skills."""

    async def list_packages(self, query: str = "") -> list[MarketplacePackage]: ...

    async def fetch_package(
        self, name: str, version: str | None = None
    ) -> MarketplacePackage: ...


class MarketplaceClient:
    """Verifies Ed25519 signatures on marketplace skill packages before install."""

    def __init__(
        self,
        transport: MarketplaceTransport,
        trusted_public_keys: dict[str, bytes],
    ) -> None:
        self._transport = transport
        self._trusted_keys = dict(trusted_public_keys)

    async def list_available(self, query: str = "") -> list[MarketplacePackage]:
        """List available marketplace skill packages."""
        return await self._transport.list_packages(query=query)

    async def download_and_install(
        self,
        name: str,
        installer: SkillInstaller,
        *,
        version: str | None = None,
        policy: OrgPolicy | None = None,
    ) -> SkillInstallResult:
        """Download package, verify Ed25519 signature + SHA-256, and install."""
        pkg = await self._transport.fetch_package(name, version=version)
        digest = compute_bundle_sha256(pkg.files)
        verify_skill_signature(
            digest.encode("ascii"),
            pkg.signature_b64,
            pkg.signer_key_id,
            self._trusted_keys,
        )
        return installer.install(
            pkg.files,
            expected_sha256=digest,
            source=SkillSource.marketplace,
            policy=policy,
        )


__all__ = ["MarketplaceClient", "MarketplacePackage", "MarketplaceTransport"]
