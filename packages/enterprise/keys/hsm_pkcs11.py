"""Offline HSM PKCS#11 key provider adapter."""

from __future__ import annotations

from packages.enterprise.keys.provider_base import OfflineAeadKeyProvider


class HsmPkcs11Provider(OfflineAeadKeyProvider):
    """Offline HSM PKCS#11 adapter using AES-256-GCM key wrapping."""

    def __init__(self, slot_id: int = 0) -> None:
        super().__init__(provider_name="hsm_pkcs11")
        self.slot_id = slot_id
