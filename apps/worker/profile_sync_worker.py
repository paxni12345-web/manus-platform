"""Encrypted browser profile S3 sync worker.

Callers: apps/worker/main.py and takeover release handler.
Constraints: Delegates encryption/storage to ProfileVault; <90 LOC.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from packages.sandbox.profile_vault import ProfileVault
from packages.sandbox.toolserver.services.browser_profile import BrowserProfileData


@dataclass
class ProfileSyncWorker:
    """Persists and restores encrypted per-user browser profiles via ProfileVault."""

    vault: ProfileVault = field(default_factory=ProfileVault)

    def sync_up(self, profile: BrowserProfileData) -> str:
        """Encrypt and upload `profile` to object storage, returning storage key."""
        return self.vault.save_profile(profile)

    def sync_down(
        self, user_id: str, profile_name: str = "default"
    ) -> BrowserProfileData | None:
        """Fetch and decrypt `user_id`'s browser profile if present."""
        return self.vault.load_profile(user_id, profile_name)
