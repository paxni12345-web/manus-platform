"""Unit tests for referral codes, rewards, and anti-abuse checks."""

from __future__ import annotations

from decimal import Decimal

import pytest

from packages.billing.referrals import ReferralService
from packages.contracts.errors import AppError


def test_referral_redeem_blocks_self_and_duplicate_and_shared_fingerprint() -> None:
    svc = ReferralService(
        default_referrer_credits=Decimal("500"),
        default_referee_credits=Decimal("250"),
    )
    svc.register_fingerprint("alice", "fp-device-1")
    svc.create_code("alice", code="ALICE500")

    with pytest.raises(AppError):
        svc.redeem("ALICE500", referee_id="alice")

    with pytest.raises(AppError):
        svc.redeem("ALICE500", referee_id="bob", referee_fingerprint="fp-device-1")

    reward = svc.redeem("ALICE500", referee_id="bob", referee_fingerprint="fp-device-2")
    assert reward.referrer_credits == Decimal("500")
    assert reward.referee_credits == Decimal("250")

    with pytest.raises(AppError):
        svc.redeem("ALICE500", referee_id="bob")
