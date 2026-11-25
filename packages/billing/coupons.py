"""Promotional coupon codes with global, per-owner, and expiry enforcement.

Callers: Billing API router and promotional campaigns.
Constraints: Strict Decimal credits; prevents redemption beyond expiry or limits.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal

from packages.billing.credits import CreditService
from packages.contracts.billing import LedgerEntry
from packages.contracts.common import utc_now
from packages.contracts.errors import AppError, ErrorCode


@dataclass(frozen=True, slots=True)
class Coupon:
    """Promotional credit coupon definition."""

    code: str
    credits: Decimal
    max_redemptions: int = 100
    max_per_owner: int = 1
    expires_at: datetime | None = None
    active: bool = True


@dataclass
class CouponService:
    """In-memory/pluggable promotional coupon registry and redeemer."""

    _coupons: dict[str, Coupon] = field(default_factory=dict)
    _total_uses: dict[str, int] = field(default_factory=dict)
    _owner_uses: dict[tuple[str, str], int] = field(default_factory=dict)

    def register(self, coupon: Coupon) -> None:
        """Register or replace a coupon by normalized uppercase code."""
        if coupon.credits <= Decimal("0"):
            raise AppError(ErrorCode.VALIDATION_ERROR, "Coupon credits must be > 0")
        if coupon.max_redemptions < 1 or coupon.max_per_owner < 1:
            raise AppError(ErrorCode.VALIDATION_ERROR, "Coupon limits must be >= 1")
        norm = coupon.code.strip().upper()
        self._coupons[norm] = Coupon(
            code=norm,
            credits=coupon.credits,
            max_redemptions=coupon.max_redemptions,
            max_per_owner=coupon.max_per_owner,
            expires_at=coupon.expires_at,
            active=coupon.active,
        )

    async def redeem(
        self,
        code: str,
        owner: str,
        *,
        credit_service: CreditService | None = None,
        now: datetime | None = None,
    ) -> tuple[Decimal, LedgerEntry | None]:
        """Validate and redeem a coupon for owner, optionally granting credits."""
        norm = code.strip().upper()
        coupon = self._coupons.get(norm)
        if coupon is None or not coupon.active:
            raise AppError(ErrorCode.VALIDATION_ERROR, f"Invalid coupon: {code!r}")

        current_time = now or utc_now()
        if coupon.expires_at is not None and current_time > coupon.expires_at:
            raise AppError(ErrorCode.VALIDATION_ERROR, f"Coupon {norm!r} has expired")

        total_used = self._total_uses.get(norm, 0)
        if total_used >= coupon.max_redemptions:
            raise AppError(
                ErrorCode.QUOTA_EXCEEDED,
                f"Coupon {norm!r} has reached maximum redemptions",
            )

        owner_key = (norm, owner)
        owner_used = self._owner_uses.get(owner_key, 0)
        if owner_used >= coupon.max_per_owner:
            raise AppError(
                ErrorCode.QUOTA_EXCEEDED,
                f"Owner {owner!r} already redeemed coupon {norm!r} maximum times",
            )

        self._total_uses[norm] = total_used + 1
        self._owner_uses[owner_key] = owner_used + 1

        entry: LedgerEntry | None = None
        if credit_service is not None:
            entry = await credit_service.grant(
                owner,
                coupon.credits,
                ref=f"coupon:{norm}",
            )
        return coupon.credits, entry


__all__ = ["Coupon", "CouponService"]
