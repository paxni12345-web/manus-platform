"""Non-disruptive customer-managed key rotation manager."""

from __future__ import annotations

from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict

from packages.contracts.enterprise import KeyConfig
from packages.enterprise.keys.provider_base import KeyProvider


class RotationRecord(BaseModel):
    """Audit record of a non-disruptive key rotation."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    org_id: str
    key_ref: str
    new_version: int
    rotated_at: datetime


class KeyRotationManager:
    """Rotates BYOK keys on schedule without breaking reads of older ciphertexts."""

    def __init__(self, provider: KeyProvider) -> None:
        self._provider = provider
        self._history: list[RotationRecord] = []

    def rotate(
        self,
        config: KeyConfig,
        *,
        now: datetime | None = None,
    ) -> tuple[KeyConfig, RotationRecord]:
        """Rotate the key in the provider and return updated KeyConfig + record."""
        if config.state in ("pending_revoke", "revoked"):
            raise ValueError(
                f"Cannot rotate key {config.key_ref!r} in state {config.state!r}"
            )
        ts = now or datetime.now(UTC)
        new_version = self._provider.rotate_key(config.key_ref)
        updated = config.model_copy(update={"state": "active", "rotated_at": ts})
        record = RotationRecord(
            org_id=config.org_id,
            key_ref=config.key_ref,
            new_version=new_version,
            rotated_at=ts,
        )
        self._history.append(record)
        return updated, record

    def is_rotation_due(
        self,
        config: KeyConfig,
        *,
        max_age_days: int = 90,
        now: datetime | None = None,
    ) -> bool:
        """Return True if the key has never rotated or exceeded max_age_days."""
        if config.rotated_at is None:
            return True
        ts = now or datetime.now(UTC)
        return (ts - config.rotated_at).days >= max_age_days

    @property
    def history(self) -> tuple[RotationRecord, ...]:
        """Return immutable history of completed rotations."""
        return tuple(self._history)
