"""Workspace installation/uninstallation service with hash & signature checks."""

from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass, field
from datetime import datetime

from packages.contracts.common import utc_now
from packages.contracts.marketplace import Listing, ListingStatus
from packages.marketplace.versions import VersionRegistry


class InstallVerificationError(PermissionError):
    """Raised when signature, hash, permissions, or listing status fails checks."""


@dataclass(frozen=True)
class InstalledPackage:
    """Record of a marketplace listing installed into a workspace."""

    workspace_id: str
    listing_id: str
    version: str
    artifact_hash: str
    granted_permissions: tuple[str, ...]
    installed_at: datetime = field(default_factory=utc_now)


def sign_artifact(artifact_bytes: bytes, signing_key: str) -> tuple[str, str]:
    """Compute SHA-256 hash and HMAC-SHA256 signature for an artifact."""
    digest = hashlib.sha256(artifact_bytes).hexdigest()
    sig = hmac.new(
        signing_key.encode("utf-8"), digest.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return digest, sig


@dataclass
class InstallService:
    """Installs and uninstalls verified marketplace listings into workspaces."""

    versions: VersionRegistry
    signing_key: str
    _installed: dict[tuple[str, str], InstalledPackage] = field(default_factory=dict)

    def install(
        self,
        *,
        workspace_id: str,
        listing: Listing,
        version: str,
        artifact_bytes: bytes,
        signature: str,
        approved_permissions: tuple[str, ...],
    ) -> InstalledPackage:
        """Verify status, hash, signature, and permissions, then install."""
        if listing.status != ListingStatus.published:
            raise InstallVerificationError(
                f"Listing {listing.id} is not published (status={listing.status})"
            )
        ver_rec = self.versions.get_version(listing.id, version)
        if ver_rec.withdrawn:
            raise InstallVerificationError(f"Version {version} has been withdrawn")

        computed_hash, expected_sig = sign_artifact(artifact_bytes, self.signing_key)
        if not hmac.compare_digest(computed_hash, ver_rec.artifact_hash):
            raise InstallVerificationError("Artifact hash mismatch")
        if not hmac.compare_digest(signature, expected_sig) or not hmac.compare_digest(
            signature, ver_rec.signature
        ):
            raise InstallVerificationError("Artifact signature verification failed")

        missing_perms = set(listing.permissions) - set(approved_permissions)
        if missing_perms:
            missing = sorted(missing_perms)
            raise InstallVerificationError(
                f"Workspace did not approve required permissions: {missing}"
            )

        self.versions.register_install(listing.id, version, workspace_id)
        pkg = InstalledPackage(
            workspace_id=workspace_id,
            listing_id=listing.id,
            version=version,
            artifact_hash=computed_hash,
            granted_permissions=tuple(listing.permissions),
        )
        self._installed[(workspace_id, listing.id)] = pkg
        return pkg

    def uninstall(self, workspace_id: str, listing_id: str) -> bool:
        """Remove an installed listing from a workspace."""
        return self._installed.pop((workspace_id, listing_id), None) is not None

    def list_installed(self, workspace_id: str) -> list[InstalledPackage]:
        """List all marketplace packages installed in a workspace."""
        return [
            pkg for (ws_id, _), pkg in self._installed.items() if ws_id == workspace_id
        ]
