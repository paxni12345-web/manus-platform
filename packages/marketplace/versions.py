"""Listing version registry, rollback, withdrawal, and vulnerability advisories."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from packages.contracts.common import utc_now


class VersionError(ValueError):
    """Raised on invalid version operations or installing a withdrawn version."""


@dataclass(frozen=True)
class ListingVersion:
    """Immutable release record for a marketplace listing."""

    listing_id: str
    version: str
    artifact_hash: str
    signature: str
    published_at: datetime = field(default_factory=utc_now)
    withdrawn: bool = False
    withdrawal_reason: str | None = None
    vulnerability_advisory: str | None = None


@dataclass(frozen=True)
class VulnerabilityNotice:
    """Notification delivered to existing installers when a version is withdrawn."""

    listing_id: str
    version: str
    workspace_id: str
    advisory: str
    sent_at: datetime = field(default_factory=utc_now)


@dataclass
class VersionRegistry:
    """Tracks listing releases, rollbacks, withdrawals, and installer notifications."""

    _versions: dict[str, dict[str, ListingVersion]] = field(default_factory=dict)
    _active_version: dict[str, str] = field(default_factory=dict)
    _installers: dict[tuple[str, str], set[str]] = field(default_factory=dict)
    _notices: list[VulnerabilityNotice] = field(default_factory=list)

    def publish_version(
        self,
        *,
        listing_id: str,
        version: str,
        artifact_hash: str,
        signature: str,
    ) -> ListingVersion:
        """Register a new version and mark it as the active release."""
        versions = self._versions.setdefault(listing_id, {})
        if version in versions:
            raise VersionError(f"Version {version} already exists for {listing_id}")
        rec = ListingVersion(
            listing_id=listing_id,
            version=version,
            artifact_hash=artifact_hash,
            signature=signature,
        )
        versions[version] = rec
        self._active_version[listing_id] = version
        return rec

    def register_install(
        self, listing_id: str, version: str, workspace_id: str
    ) -> None:
        """Record an active workspace installation for advisory delivery."""
        rec = self.get_version(listing_id, version)
        if rec.withdrawn:
            raise VersionError(f"Cannot install withdrawn version {version}")
        self._installers.setdefault((listing_id, version), set()).add(workspace_id)

    def withdraw_version(
        self,
        *,
        listing_id: str,
        version: str,
        reason: str,
        advisory: str | None = None,
    ) -> tuple[ListingVersion, list[VulnerabilityNotice]]:
        """Withdraw a version, prevent new installs, and notify existing installers."""
        rec = self.get_version(listing_id, version)
        updated = ListingVersion(
            listing_id=rec.listing_id,
            version=rec.version,
            artifact_hash=rec.artifact_hash,
            signature=rec.signature,
            published_at=rec.published_at,
            withdrawn=True,
            withdrawal_reason=reason,
            vulnerability_advisory=advisory,
        )
        self._versions[listing_id][version] = updated
        if self._active_version.get(listing_id) == version:
            fallback = self._latest_non_withdrawn(listing_id)
            if fallback:
                self._active_version[listing_id] = fallback
            else:
                self._active_version.pop(listing_id, None)

        notices: list[VulnerabilityNotice] = []
        if advisory:
            for ws_id in sorted(self._installers.get((listing_id, version), set())):
                notice = VulnerabilityNotice(
                    listing_id=listing_id,
                    version=version,
                    workspace_id=ws_id,
                    advisory=advisory,
                )
                self._notices.append(notice)
                notices.append(notice)
        return updated, notices

    def rollback(self, listing_id: str, target_version: str) -> ListingVersion:
        """Roll back the active version pointer to a prior non-withdrawn version."""
        rec = self.get_version(listing_id, target_version)
        if rec.withdrawn:
            raise VersionError(
                f"Cannot roll back to withdrawn version {target_version}"
            )
        self._active_version[listing_id] = target_version
        return rec

    def get_version(self, listing_id: str, version: str) -> ListingVersion:
        """Fetch a specific version record."""
        rec = self._versions.get(listing_id, {}).get(version)
        if rec is None:
            raise VersionError(f"Unknown version {version} for listing {listing_id}")
        return rec

    def active_version(self, listing_id: str) -> ListingVersion | None:
        """Return the currently active non-withdrawn version if any."""
        ver = self._active_version.get(listing_id)
        return self._versions[listing_id][ver] if ver else None

    def notices_for_workspace(self, workspace_id: str) -> list[VulnerabilityNotice]:
        """Return all vulnerability advisories sent to a workspace."""
        return [n for n in self._notices if n.workspace_id == workspace_id]

    def _latest_non_withdrawn(self, listing_id: str) -> str | None:
        candidates = [
            v for v in self._versions.get(listing_id, {}).values() if not v.withdrawn
        ]
        if not candidates:
            return None
        return max(candidates, key=lambda v: v.published_at).version
