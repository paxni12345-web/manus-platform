"""Unit tests for `packages.billing.coupons`."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

import pytest

from packages.billing.coupons import Coupon, CouponService
from packages.contracts.common import utc_now
from packages.contracts.errors import AppError, ErrorCode


@pytest.mark.asyncio
async def test_coupon_enforces_per_owner_global_and_expiry_limits() -> None:
    """Coupons cannot be reused past per-owner, global, or expiry limits."""
    svc = CouponService()
    now = utc_now()
    svc.register(
        Coupon(
            code="LAUNCH50",
            credits=Decimal("50"),
            max_redemptions=2,
            max_per_owner=1,
            expires_at=now + timedelta(days=7),
        )
    )

    amt, _ = await svc.redeem("launch50", "u1", now=now)
    assert amt == Decimal("50")

    # Same user cannot redeem twice
    with pytest.raises(AppError) as err_owner:
        await svc.redeem("LAUNCH50", "u1", now=now)
    assert err_owner.value.code == ErrorCode.QUOTA_EXCEEDED

    # Second user succeeds (hits global max=2)
    await svc.redeem("LAUNCH50", "u2", now=now)

    # Third user fails global max
    with pytest.raises(AppError) as err_global:
        await svc.redeem("LAUNCH50", "u3", now=now)
    assert err_global.value.code == ErrorCode.QUOTA_EXCEEDED

    # Expired coupon fails
    svc.register(
        Coupon(
            code="OLD10",
            credits=Decimal("10"),
            expires_at=now - timedelta(seconds=1),
        )
    )
    with pytest.raises(AppError) as err_exp:
        await svc.redeem("OLD10", "u1", now=now)
    assert err_exp.value.code == ErrorCode.VALIDATION_ERROR
