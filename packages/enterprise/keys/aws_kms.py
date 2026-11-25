"""Offline AWS KMS customer-managed key (CMK) provider adapter."""

from __future__ import annotations

from packages.enterprise.keys.provider_base import OfflineAeadKeyProvider


class AwsKmsProvider(OfflineAeadKeyProvider):
    """Offline AWS KMS adapter using AES-256-GCM key wrapping."""

    def __init__(self, region: str = "us-east-1") -> None:
        super().__init__(provider_name="aws_kms")
        self.region = region
