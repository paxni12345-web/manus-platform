"""Security test: MLOps blocks cross-region exfil, unconsented capture, and PII."""

from __future__ import annotations

import pytest

from packages.contracts.mlops import ConsentScope
from packages.mlops.capture.consent_filter import ConsentFilter, OrgPolicy
from packages.mlops.capture.store import ObjectStoreAdapter, RegionIsolationError
from packages.mlops.warehouse.exporter import (
    ForbiddenWarehouseColumnError,
    WarehouseExporter,
)


@pytest.mark.security
def test_mlops_blocks_cross_region_storage_access() -> None:
    """Reading or deleting an object cross-region raises RegionIsolationError."""
    store = ObjectStoreAdapter()
    key = store.put(region="ap-southeast-1", key="traj/t1.parquet", data=b"PAR1{}PAR1")
    assert store.get(region="ap-southeast-1", storage_key=key) == b"PAR1{}PAR1"

    with pytest.raises(RegionIsolationError):
        store.get(region="us-east-1", storage_key=key)
    with pytest.raises(RegionIsolationError):
        store.delete(region="eu-west-1", storage_key=key)


@pytest.mark.security
def test_mlops_blocks_unconsented_training_and_pii_warehouse_export() -> None:
    """ConsentFilter rejects none/eval_only/forbidden; WarehouseExporter blocks PII."""
    cfilter = ConsentFilter()
    policy = OrgPolicy(
        org_id="org-1",
        allow_capture=True,
        allowed_scopes=frozenset(
            {ConsentScope.training_redacted, ConsentScope.eval_only}
        ),
    )

    assert (
        cfilter.evaluate(user_scope=ConsentScope.none, org_policy=policy).allowed
        is False
    )
    assert (
        cfilter.evaluate(
            user_scope=ConsentScope.eval_only, org_policy=policy, for_training=True
        ).allowed
        is False
    )
    assert (
        cfilter.evaluate(
            user_scope=ConsentScope.training_redacted,
            org_policy=policy,
            categories=("secrets",),
        ).allowed
        is False
    )

    exporter = WarehouseExporter()
    with pytest.raises(ForbiddenWarehouseColumnError):
        exporter.export_table(
            table_name="events",
            version=1,
            region="ap-southeast-1",
            rows=({"task_id": "t1", "email": "alice@example.com"},),
        )
