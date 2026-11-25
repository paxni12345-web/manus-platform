"""Unit tests for packages.tools.ext2.cost_tags."""

from __future__ import annotations

from decimal import Decimal

from packages.tools.ext2.cost_tags import CostTag, CostTagRegistry, CostTier


def test_cost_tag_registry_tracks_billable_tools() -> None:
    reg = CostTagRegistry()
    reg.register("free_tool", CostTag(tier=CostTier.free))
    reg.register(
        "paid_api",
        CostTag(
            tier=CostTier.external_api,
            unit="request",
            unit_cost_usd=Decimal("0.02"),
            api_calls=1,
            provider="acme",
        ),
    )

    assert reg.billable_tools() == ["paid_api"]
    assert reg.estimate_cost("paid_api", units=3) == Decimal("0.06")
    assert reg.get("unregistered").tier == CostTier.free
