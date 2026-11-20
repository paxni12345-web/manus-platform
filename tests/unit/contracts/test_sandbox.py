"""Unit tests for SandboxSpec, ResourceLimits, NetworkPolicy, and Exec DTOs.

Target: packages/contracts/sandbox.py.
Constraints: Rejects negative or zero ResourceLimits and validates default deny CIDRs.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from packages.contracts.common import new_sandbox_id, new_task_id, utc_now
from packages.contracts.sandbox import (
    DEFAULT_DENY_CIDRS,
    ExecRequest,
    ExecResult,
    NetworkPolicy,
    ResourceLimits,
    SandboxInfo,
    SandboxSpec,
    SandboxStatus,
)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"cpu_cores": -0.5},
        {"cpu_cores": 0.0},
        {"memory_mb": -512},
        {"memory_mb": 0},
        {"disk_mb": -1},
        {"pids_limit": 0},
        {"cmd_timeout_s": -10},
    ],
)
def test_resource_limits_rejects_non_positive_values(
    kwargs: dict[str, float | int],
) -> None:
    """ResourceLimits must reject negative or zero resource caps."""
    with pytest.raises(ValidationError):
        ResourceLimits(**kwargs)  # type: ignore[arg-type]


def test_network_policy_defaults_and_sandbox_dtos_round_trip() -> None:
    """NetworkPolicy blocks RFC1918/metadata/loopback; Sandbox/Exec DTOs serialize."""
    policy = NetworkPolicy()
    assert policy.mode == "restricted_public"
    assert "169.254.0.0/16" in policy.deny_cidrs
    assert "10.0.0.0/8" in policy.deny_cidrs
    assert tuple(policy.deny_cidrs) == DEFAULT_DENY_CIDRS

    spec = SandboxSpec(image="manus-sandbox:latest")
    assert spec.limits.memory_mb == 1024

    info = SandboxInfo(
        id=new_sandbox_id(),
        task_id=new_task_id(),
        provider="docker",
        external_id="ctr_123",
        status=SandboxStatus.ready,
        created_at=utc_now(),
    )
    assert SandboxInfo.model_validate_json(info.model_dump_json()) == info

    exec_req = ExecRequest(command="python3 --version", timeout_s=30)
    exec_res = ExecResult(exit_code=0, stdout="Python 3.12", duration_ms=15)
    assert ExecRequest.model_validate_json(exec_req.model_dump_json()) == exec_req
    assert ExecResult.model_validate_json(exec_res.model_dump_json()) == exec_res
