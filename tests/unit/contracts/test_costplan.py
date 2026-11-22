"""Unit tests for E39 costplan contracts and Decimal invariants.

Target: packages/contracts/costplan.py.
Constraints: Validates range ordering (min <= likely <= max), Money, JSON round-trip.
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from pydantic import ValidationError

from packages.contracts.costplan import (
    BudgetChoice,
    BudgetDecision,
    CostDriver,
    CostEstimate,
    SavingsTip,
)

pytestmark = pytest.mark.unit


def test_costplan_contracts_json_round_trip() -> None:
    """CostEstimate, CostDriver, SavingsTip, and BudgetDecision round-trip cleanly."""
    est = CostEstimate(
        task_id="01JCOSTTASK000000000000001",
        min_usd=Decimal("0.05"),
        likely_usd=Decimal("0.12"),
        max_usd=Decimal("0.28"),
        confidence=0.85,
        drivers=[
            CostDriver(
                category="llm",
                label="Web search & synthesis",
                estimated_usd=Decimal("0.08"),
                share_pct=Decimal("66.67"),
            ),
            CostDriver(
                category="browser",
                label="Page rendering",
                estimated_usd=Decimal("0.04"),
                share_pct=Decimal("33.33"),
            ),
        ],
        tips=[
            SavingsTip(
                id="use_cache",
                title="Reuse prefix & semantic cache",
                estimated_savings_usd=Decimal("0.03"),
                tradeoff="Uses cached retrieval results within 10m TTL",
            )
        ],
    )
    restored = CostEstimate.model_validate_json(est.model_dump_json())
    assert restored == est

    dec = BudgetDecision(
        choice=BudgetChoice.reduce_scope,
        approved_by="usr_01",
        reason="Cap deep research fan-out at 10 sources",
    )
    assert BudgetDecision.model_validate_json(dec.model_dump_json()) == dec


def test_costplan_rejects_inverted_range_and_float_money() -> None:
    """Inverted min/likely/max bounds and float Money inputs raise ValidationError."""
    with pytest.raises(ValidationError):
        CostEstimate(
            min_usd=Decimal("0.50"),
            likely_usd=Decimal("0.30"),
            max_usd=Decimal("0.60"),
        )

    with pytest.raises(ValidationError):
        CostEstimate(
            min_usd=0.05,  # type: ignore[arg-type]
            likely_usd=Decimal("0.10"),
            max_usd=Decimal("0.20"),
        )
