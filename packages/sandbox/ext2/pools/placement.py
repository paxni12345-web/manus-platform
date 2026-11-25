"""Region/node placement respecting org data-residency locks and cost."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal


class PlacementError(RuntimeError):
    """Raised when no node satisfies residency and capacity constraints."""


@dataclass(frozen=True, slots=True)
class NodeCandidate:
    """Available compute node in a region with hourly cost and free capacity."""

    node_id: str
    region: str
    hourly_cost_usd: Decimal
    available_slots: int


def select_placement(
    nodes: list[NodeCandidate],
    *,
    locked_region: str | None = None,
    preferred_region: str | None = None,
) -> NodeCandidate:
    """Choose the lowest-cost eligible node honoring org residency locks."""
    eligible = [n for n in nodes if n.available_slots > 0]
    if locked_region is not None:
        eligible = [n for n in eligible if n.region == locked_region]
        if not eligible:
            raise PlacementError(
                f"No available nodes in locked residency region {locked_region!r}"
            )

    if not eligible:
        raise PlacementError("No available nodes with free capacity")

    if preferred_region is not None:
        regional = [n for n in eligible if n.region == preferred_region]
        if regional:
            eligible = regional

    return min(eligible, key=lambda n: (n.hourly_cost_usd, -n.available_slots))
