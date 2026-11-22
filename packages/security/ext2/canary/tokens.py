"""Canary token generation and exfiltration detection."""

from __future__ import annotations

import hashlib
import secrets
from typing import Final

from pydantic import BaseModel, ConfigDict

from packages.contracts.security_ext2 import CanaryEvent, CanaryKind

_PREFIX: Final[str] = "CNRY"


class CanaryAsset(BaseModel):
    """Issued decoy canary token, file, email, or URL."""

    model_config = ConfigDict(frozen=True)

    org_id: str
    kind: CanaryKind
    value: str
    ref_hash: str


def _hash_value(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


class CanaryRegistry:
    """Issues canary decoys and immediately emits CanaryEvent on detection."""

    def __init__(self) -> None:
        self._assets: list[CanaryAsset] = []

    def issue(
        self, org_id: str, kind: CanaryKind, *, suffix: str | None = None
    ) -> CanaryAsset:
        """Issue a unique decoy canary asset for org_id."""
        nonce = suffix or secrets.token_hex(6)
        if kind == CanaryKind.email:
            value = f"canary-{nonce}@trap.fakesite.local"
        elif kind == CanaryKind.url:
            value = f"https://trap.fakesite.local/c/{nonce}"
        elif kind == CanaryKind.file:
            value = f"CANARY_FILE_MARKER_{_PREFIX}_{nonce}"
        else:
            value = f"{_PREFIX}_TOKEN_{nonce}"

        asset = CanaryAsset(
            org_id=org_id,
            kind=kind,
            value=value,
            ref_hash=_hash_value(value),
        )
        self._assets.append(asset)
        return asset

    def scan_text(self, org_id: str, text: str, *, sink: str = "") -> list[CanaryEvent]:
        """Scan outbound or accessed text for any canary belonging to org_id."""
        events: list[CanaryEvent] = []
        for asset in self._assets:
            if asset.org_id == org_id and asset.value in text:
                events.append(
                    CanaryEvent(
                        org_id=org_id,
                        kind=asset.kind,
                        ref_hash=asset.ref_hash,
                        sink=sink,
                    )
                )
        return events
