"""Offline Google Cloud KMS customer-managed key provider adapter."""

from __future__ import annotations

from packages.enterprise.keys.provider_base import OfflineAeadKeyProvider


class GcpKmsProvider(OfflineAeadKeyProvider):
    """Offline GCP Cloud KMS adapter using AES-256-GCM key wrapping."""

    def __init__(self, location: str = "global") -> None:
        super().__init__(provider_name="gcp_kms")
        self.location = location
