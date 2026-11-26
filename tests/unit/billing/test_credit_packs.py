"""Unit tests for credit packs expiration and deterministic consumption order."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from packages.billing.credit_packs import CreditPackWallet, PackCategory
from packages.contracts.errors import AppError


def test_consumes_in_declared_category_and_expiry_order() -> None:
    now = datetime(2026, 6, 1, tzinfo=UTC)
    wallet = CreditPackWallet()
    wallet.add_pack("u1", PackCategory.top_up, Decimal("100"))
    wallet.add_pack(
        "u1",
        PackCategory.promotional,
        Decimal("30"),
        expires_at=now + timedelta(days=5),
    )
    wallet.add_pack(
        "u1",
        PackCategory.promotional,
        Decimal("20"),
        expires_at=now + timedelta(days=2),
    )
    wallet.add_pack(
        "u1",
        PackCategory.promotional,
        Decimal("50"),
        expires_at=now - timedelta(days=1),
    )  # expired

    assert wallet.available_balance("u1", now=now) == Decimal("150")
    deductions = wallet.consume("u1", Decimal("60"), now=now)
    assert [(d.category, d.amount) for d in deductions] == [
        (PackCategory.promotional, Decimal("20")),
        (PackCategory.promotional, Decimal("30")),
        (PackCategory.top_up, Decimal("10")),
    ]
    assert wallet.available_balance("u1", now=now) == Decimal("90")


def test_insufficient_balance_raises() -> None:
    wallet = CreditPackWallet()
    wallet.add_pack("u1", PackCategory.top_up, Decimal("10"))
    with pytest.raises(AppError):
        wallet.consume("u1", Decimal("20"))
