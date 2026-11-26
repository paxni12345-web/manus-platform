"""Integration test: MLOps consent revocation -> audit -> dataset rebuild lineage."""

from __future__ import annotations

import pytest

from packages.contracts.mlops import ConsentScope
from packages.mlops.datasets.builder import DatasetBuilder, DatasetItem, DatasetRecipe
from packages.mlops.privacy.consent_audit import ConsentAuditor, TrainingRowConsent


def _make_item(item_id: str, owner_hash: str, scope: ConsentScope) -> DatasetItem:
    return DatasetItem(
        item_id=item_id,
        owner_hash=owner_hash,
        text=f"Unique trajectory sample for {item_id} owned by {owner_hash}.",
        language="en",
        is_complete=True,
        judge_score=0.95,
        consent_scope=scope,
        payload={"trajectory_id": f"traj-{item_id}"},
    )


@pytest.mark.integration
def test_mlops_consent_revocation_excludes_data_from_rebuilt_dataset() -> None:
    builder = DatasetBuilder()
    recipe = DatasetRecipe(
        name="sft-clean",
        version="1.0.0",
        train_ratio=1.0,
        val_ratio=0.0,
        test_ratio=0.0,
    )
    items_v1 = (
        _make_item(
            "item-1", "owner_hash_aaaaaaaaaaaaaaaa", ConsentScope.training_redacted
        ),
        _make_item(
            "item-2", "owner_hash_bbbbbbbbbbbbbbbb", ConsentScope.training_redacted
        ),
    )
    ds_v1 = builder.build(items=items_v1, recipe=recipe)
    assert len(ds_v1.splits.train) == 2

    # Owner B revokes consent -> ConsentAuditor flags row-2 for deletion
    auditor = ConsentAuditor()
    rows = (
        TrainingRowConsent(
            row_id="row-1",
            trajectory_id="traj-item-1",
            owner_hash="owner_hash_aaaaaaaaaaaaaaaa",
            consent_scope=ConsentScope.training_redacted,
        ),
        TrainingRowConsent(
            row_id="row-2",
            trajectory_id="traj-item-2",
            owner_hash="owner_hash_bbbbbbbbbbbbbbbb",
            consent_scope=ConsentScope.training_redacted,
        ),
    )
    report = auditor.audit(
        rows, revoked_owners=frozenset({"owner_hash_bbbbbbbbbbbbbbbb"})
    )
    assert report.valid_row_ids == ("row-1",)
    assert report.flagged_for_deletion == ("row-2",)
    assert report.revoked_trajectory_ids == ("traj-item-2",)

    # Rebuilt dataset after deletion excludes Owner B's trajectory
    items_v2 = (
        _make_item(
            "item-1", "owner_hash_aaaaaaaaaaaaaaaa", ConsentScope.training_redacted
        ),
        _make_item("item-2", "owner_hash_bbbbbbbbbbbbbbbb", ConsentScope.none),
    )
    ds_v2 = builder.build(
        items=items_v2,
        recipe=DatasetRecipe(
            name="sft-clean",
            version="1.0.1",
            train_ratio=1.0,
            val_ratio=0.0,
            test_ratio=0.0,
        ),
    )
    kept_owners = {it.owner_hash for it in ds_v2.splits.train}
    assert kept_owners == {"owner_hash_aaaaaaaaaaaaaaaa"}
    assert ds_v2.fingerprint != ds_v1.fingerprint
