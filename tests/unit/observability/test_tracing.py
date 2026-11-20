"""Unit tests for packages/observability/tracing.py spans, decorators, and W3C.

Verifies nested parent-child spans, sync/async @traced, exceptions, and traceparent.
"""

from __future__ import annotations

import pytest

from packages.observability.context import bind, clear_context
from packages.observability.tracing import (
    bind_trace_from_carrier,
    clear_finished_spans,
    configure_tracing,
    extract_trace_context,
    get_current_span,
    get_finished_spans,
    get_tracer,
    inject_trace_context,
    start_span,
    traced,
)


def test_nested_spans_parent_child_linkage() -> None:
    clear_context()
    clear_finished_spans()
    configure_tracing(enabled=False)
    assert get_tracer() is start_span

    with bind(task_id="tsk_trace"), start_span("parent.op") as parent:
        parent.set_attribute("stage", "plan")
        with start_span("child.op") as child:
            child.add_event("step", {"idx": 1})
            assert child.parent_span_id == parent.span_id
            assert child.trace_id == parent.trace_id
            assert get_current_span() is child
        assert get_current_span() is parent

    spans = get_finished_spans()
    assert [s.name for s in spans] == ["child.op", "parent.op"]
    assert spans[0].parent_span_id == spans[1].span_id
    assert spans[1].attributes["task_id"] == "tsk_trace"
    assert spans[1].duration_ms >= 0.0


def test_traceparent_round_trip_and_carrier_binding() -> None:
    clear_context()
    clear_finished_spans()
    trace_id = "0af7651916cd43dd8448eb211c80319c"
    span_id = "b7ad6b7169203331"
    carrier = {"traceparent": f"00-{trace_id}-{span_id}-01"}

    assert extract_trace_context(carrier) == (trace_id, span_id)
    with bind_trace_from_carrier(carrier, span_name="worker.run") as span:
        assert span.trace_id == trace_id
        assert span.parent_span_id == span_id
        injected = inject_trace_context({})
        assert injected["trace_id"] == trace_id
        assert injected["traceparent"].startswith(f"00-{trace_id}-")


async def test_traced_sync_async_and_exception_recording() -> None:
    clear_context()
    clear_finished_spans()

    @traced("sync.calc", attributes={"kind": "math"})
    def add(a: int, b: int) -> int:
        return a + b

    @traced
    async def fail_async() -> None:
        raise ValueError("bad input")

    assert add(2, 3) == 5
    with pytest.raises(ValueError, match="bad input"):
        await fail_async()

    spans = get_finished_spans()
    assert spans[0].name == "sync.calc"
    assert spans[0].attributes["kind"] == "math"
    assert spans[1].status == "error"
    assert spans[1].error_type == "ValueError"
    assert configure_tracing(service_name="test-svc", enabled=True) is True
    configure_tracing(enabled=False)
