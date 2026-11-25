"""Offline Azure Key Vault customer-managed key provider adapter."""

from __future__ import annotations

from packages.enterprise.keys.provider_base import OfflineAeadKeyProvider


class AzureKeyVaultProvider(OfflineAeadKeyProvider):
    """Offline Azure Key Vault adapter using AES-256-GCM key wrapping."""

    def __init__(self, vault_uri: str = "https://vault.local") -> None:
        super().__init__(provider_name="azure_kv")
        self.vault_uri = vault_uri
