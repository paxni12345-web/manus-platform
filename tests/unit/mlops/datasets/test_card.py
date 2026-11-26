"""Unit tests for dataset card generation."""

from __future__ import annotations

from packages.contracts.mlops import ConsentScope
from packages.mlops.datasets.card import generate_dataset_card
from packages.mlops.datasets.stats import compute_dataset_stats


def test_dataset_card_contains_all_required_sections() -> None:
    stats = compute_dataset_stats(
        ({"language": "th", "outcome": "success", "tools": ["search"], "text": "สวัสดี"},)
    )
    card = generate_dataset_card(
        name="thai-assistant-sft",
        version="v1.0.0",
        provenance="Redacted production trajectories (ap-southeast-1)",
        consent_scopes=(ConsentScope.training_redacted,),
        filters_applied=("QualityFilter(min_score=0.75)", "Decontaminator"),
        limitations=("Thai & English only; no medical/legal advice",),
        stats=stats,
    )
    md = card.to_markdown()
    for heading in (
        "## Provenance",
        "## Consent",
        "## Filters Applied",
        "## Limitations",
        "## Statistics",
    ):
        assert heading in md
