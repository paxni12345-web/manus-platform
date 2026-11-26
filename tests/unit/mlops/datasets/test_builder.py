"""Unit tests for deterministic versioned DatasetBuilder."""

from __future__ import annotations

from packages.contracts.mlops import ConsentScope
from packages.mlops.datasets.builder import DatasetBuilder, DatasetItem, DatasetRecipe


def _item(idx: int, owner: str, text: str) -> DatasetItem:
    return DatasetItem(
        item_id=f"item-{idx:03d}",
        owner_hash=owner,
        text=text,
        language="en",
        is_complete=True,
        judge_score=0.9,
        consent_scope=ConsentScope.training_redacted,
        payload={"idx": idx},
    )


def test_reproducible_build_with_same_seed_and_version() -> None:
    items = (
        _item(1, "user-a" * 4, "First distinct training prompt example"),
        _item(2, "user-b" * 4, "Second completely different prompt example"),
        _item(3, "user-c" * 4, "Third unique prompt for verification"),
    )
    recipe = DatasetRecipe(name="core-sft", version="v1.0.0", seed=123)
    builder = DatasetBuilder()

    build_1 = builder.build(items=items, recipe=recipe)
    build_2 = builder.build(items=tuple(reversed(items)), recipe=recipe)

    assert build_1.fingerprint == build_2.fingerprint
    assert [x.item_id for x in build_1.splits.train] == [
        x.item_id for x in build_2.splits.train
    ]
    assert build_1.spec.version == "v1.0.0"
