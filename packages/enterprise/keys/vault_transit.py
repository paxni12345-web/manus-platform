"""Offline HashiCorp Vault Transit key provider adapter."""

from __future__ import annotations

from packages.enterprise.keys.provider_base import OfflineAeadKeyProvider


class VaultTransitProvider(OfflineAeadKeyProvider):
    """Offline HashiCorp Vault Transit adapter using AES-256-GCM key wrapping."""

    def __init__(self, mount_path: str = "transit") -> None:
        super().__init__(provider_name="vault_transit")
        self.mount_path = mount_path
