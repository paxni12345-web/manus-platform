"""Unit tests for enterprise data residency enforcement."""

from __future__ import annotations

import pytest

from packages.enterprise.residency import (
    RegionMap,
    ResidencyEnforcer,
    ResidencyViolationError,
    ResourceKind,
)


def _make_enforcer() -> ResidencyEnforcer:
    rmap = RegionMap()
    rmap.register_org("org-eu", "eu-west-1")
    rmap.register_org("org-multi", "us-east-1", {"eu-west-1"})
    return ResidencyEnforcer(rmap)


def test_allows_in_region_llm_and_storage_calls() -> None:
    enforcer = _make_enforcer()
    llm = enforcer.enforce_llm_call("org-eu", "eu-west-1", "llm.eu-west-1.internal")
    storage = enforcer.enforce_storage_call(
        "org-eu", "eu-west-1", "s3.eu-west-1.internal"
    )
    assert llm.allowed is True
    assert storage.allowed is True


def test_rejects_cross_region_calls() -> None:
    enforcer = _make_enforcer()
    with pytest.raises(ResidencyViolationError, match="not in allowed regions"):
        enforcer.enforce_llm_call("org-eu", "us-east-1")
    with pytest.raises(ResidencyViolationError, match="not in allowed regions"):
        enforcer.enforce_storage_call("org-eu", "ap-southeast-1")
    with pytest.raises(ResidencyViolationError, match="not in allowed regions"):
        enforcer.enforce_db_call("org-eu", "us-east-1")


def test_rejects_endpoint_mismatch_for_region() -> None:
    enforcer = _make_enforcer()
    with pytest.raises(ResidencyViolationError, match="does not belong to region"):
        enforcer.enforce_call(
            "org-multi",
            ResourceKind.storage,
            "eu-west-1",
            endpoint="s3.us-east-1.internal",
        )


def test_rejects_unregistered_org_fail_closed() -> None:
    enforcer = _make_enforcer()
    decision = enforcer.check_call("org-unknown", ResourceKind.llm, "us-east-1")
    assert decision.allowed is False
    assert "no registered residency" in decision.reason
