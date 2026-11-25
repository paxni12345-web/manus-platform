"""Customer key revocation (crypto-shred) with confirmation and grace period."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from pydantic import BaseModel, ConfigDict

from packages.contracts.enterprise import KeyConfig
from packages.enterprise.keys.provider_base import KeyProvider


class RevocationConfirmationError(PermissionError):
    """Raised when confirmation token is invalid or grace period has not elapsed."""


class RevocationPlan(BaseModel):
    """Pending crypto-shredding plan with explicit warning and grace period."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    org_id: str
    key_ref: str
    confirmation_token: str
    warning: str
    requested_at: datetime
    execute_after: datetime


class KeyRevocationManager:
    """Manages two-step customer key revocation with warning and grace period."""

    def __init__(self, provider: KeyProvider) -> None:
        self._provider = provider
        self._plans: dict[str, RevocationPlan] = {}

    def initiate_revocation(
        self,
        config: KeyConfig,
        confirmation_token: str,
        *,
        grace_period_seconds: int = 3600,
        now: datetime | None = None,
    ) -> tuple[KeyConfig, RevocationPlan]:
        """Put a key into pending_revoke with a warning and grace period."""
        if len(confirmation_token.strip()) < 8:
            raise RevocationConfirmationError(
                "Confirmation token must be at least 8 characters"
            )
        if config.state == "revoked":
            raise RevocationConfirmationError("Key is already revoked")
        ts = now or datetime.now(UTC)
        plan = RevocationPlan(
            org_id=config.org_id,
            key_ref=config.key_ref,
            confirmation_token=confirmation_token,
            warning=(
                f"WARNING: Revoking {config.key_ref} will permanently crypto-shred "
                "all data encrypted under this key."
            ),
            requested_at=ts,
            execute_after=ts + timedelta(seconds=grace_period_seconds),
        )
        self._plans[config.key_ref] = plan
        return config.model_copy(update={"state": "pending_revoke"}), plan

    def cancel_revocation(self, config: KeyConfig) -> KeyConfig:
        """Cancel a pending revocation during the grace period."""
        if config.state != "pending_revoke":
            raise RevocationConfirmationError("Key is not pending revocation")
        self._plans.pop(config.key_ref, None)
        return config.model_copy(update={"state": "active"})

    def finalize_revocation(
        self,
        config: KeyConfig,
        confirmation_token: str,
        *,
        now: datetime | None = None,
    ) -> KeyConfig:
        """Finalize crypto-shredding after confirmation and grace period."""
        plan = self._plans.get(config.key_ref)
        if plan is None or config.state != "pending_revoke":
            raise RevocationConfirmationError(
                "No pending revocation plan found for key"
            )
        if confirmation_token != plan.confirmation_token:
            raise RevocationConfirmationError("Invalid revocation confirmation token")
        ts = now or datetime.now(UTC)
        if ts < plan.execute_after:
            raise RevocationConfirmationError(
                f"Grace period active until {plan.execute_after.isoformat()}"
            )
        self._provider.revoke_key(config.key_ref)
        self._plans.pop(config.key_ref, None)
        return config.model_copy(update={"state": "revoked", "revoked_at": ts})
