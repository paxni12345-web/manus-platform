"""Unit tests for packages/agent_core/quality/fact_cross_check.py."""

from __future__ import annotations

from packages.agent_core.quality.fact_cross_check import FactClaim, cross_check_facts


def test_fact_cross_check_flags_single_source_numbers() -> None:
    claims = [
        FactClaim("Market size $50B", ("https://a.com", "https://b.com")),
        FactClaim("Growth 12%", ("https://a.com",)),
        FactClaim(
            "Internal estimate 5%", ("https://a.com",), marked_single_source=True
        ),
    ]
    res = cross_check_facts(claims)
    assert res.ok is False
    assert res.single_source_claims == ["Growth 12%"]
