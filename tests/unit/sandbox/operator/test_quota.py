"""Unit tests for OrgQuotaSpec manifests and admission checks."""

from __future__ import annotations

from packages.sandbox.operator.quota import (
    OrgQuotaSpec,
    build_limit_range_manifest,
    build_resource_quota_manifest,
    check_org_admission,
)


def test_build_quota_and_limit_range_manifests() -> None:
    spec = OrgQuotaSpec(
        org_id="org-acme",
        namespace="ns-acme",
        max_pods=10,
        cpu_cores_limit=16.0,
        memory_gb_limit=32,
    )
    rq = build_resource_quota_manifest(spec)
    assert rq["kind"] == "ResourceQuota"
    assert rq["spec"]["hard"]["pods"] == "10"
    assert rq["spec"]["hard"]["limits.memory"] == "32Gi"

    lr = build_limit_range_manifest(spec)
    assert lr["kind"] == "LimitRange"
    assert lr["spec"]["limits"][0]["max"]["memory"] == "16Gi"


def test_check_org_admission_rejects_over_quota() -> None:
    spec = OrgQuotaSpec(
        org_id="org-acme",
        namespace="ns-acme",
        max_pods=5,
        cpu_cores_limit=8.0,
        memory_gb_limit=8,
    )
    ok, reason = check_org_admission(
        spec,
        current_pods=4,
        current_cpu_cores=6.0,
        current_memory_mb=6144,
        requested_cpu_cores=2.0,
        requested_memory_mb=2048,
    )
    assert ok is True
    assert reason == "admitted"

    pod_fail, pod_reason = check_org_admission(
        spec,
        current_pods=5,
        current_cpu_cores=2.0,
        current_memory_mb=1024,
        requested_cpu_cores=1.0,
        requested_memory_mb=512,
    )
    assert pod_fail is False
    assert "Pod quota" in pod_reason

    cpu_fail, cpu_reason = check_org_admission(
        spec,
        current_pods=1,
        current_cpu_cores=7.0,
        current_memory_mb=1024,
        requested_cpu_cores=2.0,
        requested_memory_mb=512,
    )
    assert cpu_fail is False
    assert "CPU quota" in cpu_reason

    mem_fail, mem_reason = check_org_admission(
        spec,
        current_pods=1,
        current_cpu_cores=1.0,
        current_memory_mb=7168,
        requested_cpu_cores=1.0,
        requested_memory_mb=2048,
    )
    assert mem_fail is False
    assert "Memory quota" in mem_reason
