"""Tests for residency-locked node placement."""

from __future__ import annotations

from decimal import Decimal

import pytest

from packages.sandbox.ext2.pools.placement import (
    NodeCandidate,
    PlacementError,
    select_placement,
)


def test_locked_region_org_never_placed_cross_region() -> None:
    nodes = [
        NodeCandidate("n-us", "us-east-1", Decimal("0.10"), available_slots=10),
        NodeCandidate("n-sg", "ap-southeast-1", Decimal("0.30"), available_slots=4),
    ]
    chosen = select_placement(nodes, locked_region="ap-southeast-1")
    assert chosen.region == "ap-southeast-1"
    assert chosen.node_id == "n-sg"


def test_locked_region_with_no_capacity_raises_instead_of_spilling() -> None:
    nodes = [NodeCandidate("n-us", "us-east-1", Decimal("0.10"), available_slots=10)]
    with pytest.raises(PlacementError):
        select_placement(nodes, locked_region="eu-central-1")
