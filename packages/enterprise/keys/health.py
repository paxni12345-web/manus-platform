"""Key provider health monitor with strict fail-closed enforcement."""

from __future__ import annotations

from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict

from packages.contracts.enterprise import KeyConfig
from packages.enterprise.keys.provider_base import (
    KeyProvider,
    KeyUnavailableError,
    OfflineAeadKeyProvider,
)


class KeyHealthStatus(BaseModel):
    """Health, permission, and expiry status for a customer-managed key."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    org_id: str
    key_ref: str
    healthy: bool
    expiring_soon: bool = False
    days_until_expiry: int | None = None
    reason: str


class KeyHealthMonitor:
    """Monitors key provider availability and enforces fail-closed encryption."""

    def __init__(
        self,
        provider: KeyProvider,
        *,
        expiry_warning_days: int = 14,
    ) -> None:
        self._provider = provider
        self._expiry_warning_days = expiry_warning_days

    def check_health(
        self,
        config: KeyConfig,
        *,
        now: datetime | None = None,
    ) -> KeyHealthStatus:
        """Inspect provider health, permissions, and upcoming key expiration."""
        if config.state == "revoked":
            return KeyHealthStatus(
                org_id=config.org_id,
                key_ref=config.key_ref,
                healthy=False,
                reason="key is revoked",
            )
        healthy = (
            self._provider.is_healthy(config.key_ref, now=now)
            if isinstance(self._provider, OfflineAeadKeyProvider)
            else self._provider.is_healthy(config.key_ref)
        )
        if not healthy:
            return KeyHealthStatus(
                org_id=config.org_id,
                key_ref=config.key_ref,
                healthy=False,
                reason="key provider unavailable, unpermitted, or expired",
            )

        days_left: int | None = None
        expiring_soon = False
        if isinstance(self._provider, OfflineAeadKeyProvider):
            expires_at = self._provider.get_expiry(config.key_ref)
            if expires_at is not None:
                ts = now or datetime.now(UTC)
                days_left = max(0, (expires_at - ts).days)
                expiring_soon = days_left <= self._expiry_warning_days

        return KeyHealthStatus(
            org_id=config.org_id,
            key_ref=config.key_ref,
            healthy=True,
            expiring_soon=expiring_soon,
            days_until_expiry=days_left,
            reason="key provider healthy",
        )

    def require_healthy_encryption(
        self,
        config: KeyConfig,
        *,
        now: datetime | None = None,
    ) -> KeyHealthStatus:
        """Fail closed if the key provider is unhealthy; never bypass encryption."""
        status = self.check_health(config, now=now)
        if not status.healthy:
            raise KeyUnavailableError(
                f"Fail-closed encryption block for {config.key_ref!r}: {status.reason}"
            )
        return status
