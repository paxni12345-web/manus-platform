"""Referral codes, reward issuance, and anti-abuse enforcement.

Callers: Signup onboarding flow and CreditService reward granters.
Constraints: Blocks self-referrals, duplicate referee claims, and shared fingerprints.
"""

from __future__ import annotations

import secrets
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal

from packages.contracts.common import utc_now
from packages.contracts.errors import AppError, ErrorCode


@dataclass(frozen=True, slots=True)
class ReferralCode:
    """Unique referral code owned by an existing user."""

    code: str
    referrer_id: str
    reward_credits: Decimal
    created_at: datetime = field(default_factory=utc_now)


@dataclass(frozen=True, slots=True)
class ReferralReward:
    """Issued referral reward record for both referrer and referee."""

    code: str
    referrer_id: str
    referee_id: str
    referrer_credits: Decimal
    referee_credits: Decimal
    redeemed_at: datetime


class ReferralService:
    """Manages referral code issuance and anti-abuse redemption checks."""

    def __init__(
        self,
        *,
        default_referrer_credits: Decimal = Decimal("500"),
        default_referee_credits: Decimal = Decimal("250"),
    ) -> None:
        self.default_referrer_credits = default_referrer_credits
        self.default_referee_credits = default_referee_credits
        self._codes: dict[str, ReferralCode] = {}
        self._redeemed_referees: set[str] = set()
        self._owner_fingerprints: dict[str, set[str]] = {}
        self._rewards: list[ReferralReward] = []

    def register_fingerprint(self, user_id: str, fingerprint: str) -> None:
        """Record a device/payment fingerprint for self-referral detection."""
        if fingerprint.strip():
            self._owner_fingerprints.setdefault(user_id, set()).add(fingerprint.strip())

    def create_code(
        self,
        referrer_id: str,
        *,
        code: str | None = None,
        reward_credits: Decimal | None = None,
    ) -> ReferralCode:
        """Create or return a referral code for referrer_id."""
        if not referrer_id.strip():
            raise AppError(ErrorCode.VALIDATION_ERROR, "referrer_id is required")
        token = (code or f"REF-{secrets.token_hex(4).upper()}").strip().upper()
        if token in self._codes:
            raise AppError(ErrorCode.VALIDATION_ERROR, f"Code {token} already exists")
        entry = ReferralCode(
            code=token,
            referrer_id=referrer_id,
            reward_credits=reward_credits or self.default_referrer_credits,
        )
        self._codes[token] = entry
        return entry

    def redeem(
        self,
        code: str,
        *,
        referee_id: str,
        referee_fingerprint: str | None = None,
    ) -> ReferralReward:
        """Redeem a referral code after enforcing anti-abuse rules."""
        normalized = code.strip().upper()
        entry = self._codes.get(normalized)
        if entry is None:
            raise AppError(ErrorCode.VALIDATION_ERROR, "Invalid referral code")
        if referee_id == entry.referrer_id:
            raise AppError(ErrorCode.AUTH_FORBIDDEN, "Self-referral is not permitted")
        if referee_id in self._redeemed_referees:
            raise AppError(
                ErrorCode.AUTH_FORBIDDEN,
                "Referee has already claimed a referral reward",
            )
        if referee_fingerprint:
            fp = referee_fingerprint.strip()
            if fp in self._owner_fingerprints.get(entry.referrer_id, set()):
                raise AppError(
                    ErrorCode.AUTH_FORBIDDEN,
                    "Referral blocked: matching device or payment fingerprint",
                )

        self._redeemed_referees.add(referee_id)
        reward = ReferralReward(
            code=normalized,
            referrer_id=entry.referrer_id,
            referee_id=referee_id,
            referrer_credits=entry.reward_credits,
            referee_credits=self.default_referee_credits,
            redeemed_at=utc_now(),
        )
        self._rewards.append(reward)
        return reward


__all__ = ["ReferralCode", "ReferralReward", "ReferralService"]
