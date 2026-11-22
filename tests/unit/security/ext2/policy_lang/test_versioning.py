"""Unit tests for policy versioning and immediate audited rollback."""

from __future__ import annotations

from packages.security.ext2.policy_lang.versioning import PolicyVersionStore


def test_rollback_takes_effect_immediately_and_records_audit() -> None:
    store = PolicyVersionStore()
    v1 = store.publish(
        "org_1", "default ask\nrule r1: allow tool file_read", actor="alice"
    )
    v2 = store.publish(
        "org_1", "default deny\nrule r1: deny tool file_read", actor="bob"
    )

    assert store.get_active("org_1") == v2

    rolled = store.rollback("org_1", v1.version, actor="alice", reason="v2 too strict")
    assert rolled.version == 1
    assert store.get_active("org_1") == v1
    assert len(store.audit_log) == 3
    assert store.audit_log[-1].action == "rollback"
    assert store.audit_log[-1].reason == "v2 too strict"
