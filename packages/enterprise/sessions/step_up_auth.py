"""Step-up re-authentication gate for high-risk enterprise actions."""

from __future__ import annotations

import secrets
from datetime import UTC, datetime, timedelta
from enum import StrEnum

from pydantic import BaseModel, ConfigDict

from packages.contracts.enterprise import SessionPolicy


class RiskyAction(StrEnum):
    """High-risk operations requiring recent step-up authentication."""

    rotate_key = "rotate_key"
    revoke_key = "revoke_key"
    delete_data = "delete_data"
    export_data = "export_data"
    modify_ip_allowlist = "modify_ip_allowlist"
    grant_break_glass = "grant_break_glass"


class StepUpRequiredError(PermissionError):
    """Raised when a risky action is attempted without verified step-up auth."""


class StepUpChallenge(BaseModel):
    """Step-up authentication challenge and verification state."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    challenge_id: str
    session_id: str
    actor_id: str
    action: RiskyAction
    issued_at: datetime
    expires_at: datetime
    verified_at: datetime | None = None
    method: str | None = None


class StepUpAuthGate:
    """Requires fresh re-authentication before executing risky actions."""

    def __init__(self, *, grant_ttl_seconds: int = 300) -> None:
        self._grant_ttl_seconds = grant_ttl_seconds
        self._challenges: dict[str, StepUpChallenge] = {}

    def issue_challenge(
        self,
        session_id: str,
        actor_id: str,
        action: RiskyAction,
        *,
        now: datetime | None = None,
    ) -> StepUpChallenge:
        """Issue a time-bounded step-up challenge for a specific risky action."""
        ts = now or datetime.now(UTC)
        cid = f"stepup_{secrets.token_hex(8)}"
        challenge = StepUpChallenge(
            challenge_id=cid,
            session_id=session_id,
            actor_id=actor_id,
            action=action,
            issued_at=ts,
            expires_at=ts + timedelta(seconds=self._grant_ttl_seconds),
        )
        self._challenges[cid] = challenge
        return challenge

    def verify_challenge(
        self,
        challenge_id: str,
        *,
        method: str = "webauthn",
        now: datetime | None = None,
    ) -> StepUpChallenge:
        """Mark a step-up challenge as verified if not expired."""
        challenge = self._challenges.get(challenge_id)
        if challenge is None:
            raise StepUpRequiredError(f"Unknown step-up challenge: {challenge_id!r}")
        ts = now or datetime.now(UTC)
        if ts > challenge.expires_at:
            raise StepUpRequiredError("Step-up challenge expired")
        verified = challenge.model_copy(update={"verified_at": ts, "method": method})
        self._challenges[challenge_id] = verified
        return verified

    def require_step_up(
        self,
        policy: SessionPolicy,
        session_id: str,
        action: RiskyAction,
        *,
        now: datetime | None = None,
    ) -> StepUpChallenge | None:
        """Enforce step-up auth when policy.require_step_up_for_risky is enabled."""
        if not policy.require_step_up_for_risky:
            return None
        ts = now or datetime.now(UTC)
        for challenge in self._challenges.values():
            if (
                challenge.session_id == session_id
                and challenge.action == action
                and challenge.verified_at is not None
                and ts <= challenge.expires_at
            ):
                return challenge
        raise StepUpRequiredError(
            f"Step-up authentication required for {action} in session {session_id!r}"
        )
