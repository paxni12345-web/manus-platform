"""Unit tests for packages/observability/context.py ContextVars and isolation.

Verifies binding, nesting, restoration on exception, and asyncio task isolation.
"""

from __future__ import annotations

import asyncio

import pytest

from packages.observability.context import (
    ObservabilityContext,
    bind,
    clear_context,
    ensure_request_id,
    get_context,
    get_context_snapshot,
    get_request_id,
    get_step_id,
    get_task_id,
    get_trace_id,
    get_user_id,
    set_request_id,
    set_task_id,
)


def test_bind_nested_and_restores_on_exception() -> None:
    clear_context()
    assert get_context() == {}
    with bind(request_id="req_1", task_id="tsk_1", user_id="usr_1"):
        assert get_task_id() == "tsk_1"
        assert get_user_id() == "usr_1"
        with pytest.raises(RuntimeError), bind(step_id="stp_2", trace_id="t" * 32):
            assert get_step_id() == "stp_2"
            assert get_trace_id() == "t" * 32
            raise RuntimeError("boom")
        assert get_step_id() is None
        assert get_task_id() == "tsk_1"
    assert get_context() == {}


def test_snapshot_and_ensure_request_id() -> None:
    clear_context()
    generated = ensure_request_id()
    assert len(generated) >= 16
    assert get_request_id() == generated
    set_request_id("req_fixed")
    set_task_id("tsk_9")
    snap = get_context_snapshot()
    assert isinstance(snap, ObservabilityContext)
    assert snap.to_dict() == {"request_id": "req_fixed", "task_id": "tsk_9"}
    clear_context()


async def test_asyncio_task_context_isolation() -> None:
    clear_context()

    async def worker(task_id: str, step_id: str, delay: float) -> dict[str, str]:
        with bind(task_id=task_id, step_id=step_id):
            await asyncio.sleep(delay)
            return get_context()

    res_a, res_b = await asyncio.gather(
        worker("tsk_alpha", "stp_1", 0.02),
        worker("tsk_beta", "stp_2", 0.01),
    )
    assert res_a == {"task_id": "tsk_alpha", "step_id": "stp_1"}
    assert res_b == {"task_id": "tsk_beta", "step_id": "stp_2"}
    assert get_context() == {}
