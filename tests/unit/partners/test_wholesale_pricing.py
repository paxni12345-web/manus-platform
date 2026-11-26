"""Unit tests for partner wholesale pricing across effective time windows."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

import pytest

from packages.partners.wholesale_pricing import (
    VolumeTier,
    WholesaleContract,
    calculate_wholesale_total,
)


def test_wholesale_pricing_respects_effective_window_and_tiers() -> None:
    q1 = WholesaleContract(
        partner_id="p-1",
        sku="seat-pro",
        base_unit_price=Decimal("20.00"),
        effective_from=datetime(2026, 1, 1, tzinfo=UTC),
        effective_until=datetime(2026, 4, 1, tzinfo=UTC),
        tiers=(VolumeTier(min_units=10, discount_pct=Decimal("10")),),
    )
    q2 = WholesaleContract(
        partner_id="p-1",
        sku="seat-pro",
        base_unit_price=Decimal("20.00"),
        effective_from=datetime(2026, 4, 1, tzinfo=UTC),
        effective_until=datetime(2026, 7, 1, tzinfo=UTC),
        tiers=(VolumeTier(min_units=10, discount_pct=Decimal("25")),),
    )

    total_q1 = calculate_wholesale_total(
        [q1, q2],
        partner_id="p-1",
        sku="seat-pro",
        units=10,
        at=datetime(2026, 2, 15, tzinfo=UTC),
    )
    assert total_q1 == Decimal("180.00")

    total_q2 = calculate_wholesale_total(
        [q1, q2],
        partner_id="p-1",
        sku="seat-pro",
        units=10,
        at=datetime(2026, 4, 1, tzinfo=UTC),
    )
    assert total_q2 == Decimal("150.00")

    with pytest.raises(LookupError):
        calculate_wholesale_total(
            [q1, q2],
            partner_id="p-1",
            sku="seat-pro",
            units=10,
            at=datetime(2026, 8, 1, tzinfo=UTC),
        )
