"""Unit tests for SandboxOperator runner and handler wiring."""

from __future__ import annotations

import pytest

from packages.sandbox.operator.handlers import InMemoryClusterClient
from packages.sandbox.operator.main import (
    OperatorConfig,
    SandboxOperator,
    create_default_operator,
)
from packages.sandbox.operator.pool_controller import PoolConfig


async def test_sandbox_operator_run_once_and_loop(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    counter = 0

    def next_id() -> str:
        nonlocal counter
        counter += 1
        return f"op{counter:010d}00000000000000"

    monkeypatch.setattr("packages.sandbox.operator.pool_controller.new_ulid", next_id)
    default_op = create_default_operator()
    assert default_op.registry.get("claim.reconcile") is not None
    assert default_op.registry.get("claim.delete") is not None

    cluster = InMemoryClusterClient()
    cfg = OperatorConfig(
        namespace="manus-test",
        reap_interval_seconds=0.0,
        pool_configs=[
            PoolConfig(
                name="minimal",
                namespace="manus-test",
                image="manus/sandbox-minimal:latest",
                min_ready=2,
                max_ready=5,
            )
        ],
    )
    op = SandboxOperator(cluster=cluster, config=cfg)

    await op.run_once(active_claim_sandbox_ids=set(), request_rate_per_min=0.0)
    pods = await cluster.list_pods("manus-test")
    assert len(pods) == 2

    await op.run_loop(max_cycles=1)
    assert len(await cluster.list_pods("manus-test")) == 2
