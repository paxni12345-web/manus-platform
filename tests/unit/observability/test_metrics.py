"""Unit tests for packages/observability/metrics.py registry and cardinality guards.

Verifies all core runtime metrics, Prometheus text output, and forbidden labels.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from packages.observability.metrics import (
    CounterMetric,
    GaugeMetric,
    HistogramMetric,
    configure_metrics,
    get_metrics,
    record_llm_cost,
    record_llm_tokens,
    record_sandbox_create,
    record_step_duration,
    record_task_duration,
    record_task_status,
    render_prometheus_text,
    reset_metrics,
)


def test_core_metrics_and_prometheus_exposition() -> None:
    reset_metrics()
    reg = configure_metrics(use_prometheus=False)
    assert reg is get_metrics()

    assert record_task_status("done") == 1.0
    record_task_duration(12.5)
    record_step_duration("shell_exec", 0.25)
    record_llm_tokens("claude-sonnet-4", "input", 500)
    record_llm_cost(Decimal("0.0125"))
    record_sandbox_create(1.75)
    assert reg.sse_clients.inc(2.0) == 2.0
    assert reg.sse_clients.dec(1.0) == 1.0

    text = render_prometheus_text()
    for name in (
        "tasks_total",
        "task_duration",
        "step_duration",
        "llm_tokens",
        "llm_cost_usd",
        "sandbox_create_seconds",
        "sse_clients",
    ):
        assert name in text
    assert 'tasks_total{status="done"} 1.0' in text
    assert 'step_duration_count{tool="shell_exec"} 1' in text


def test_high_cardinality_and_label_validation() -> None:
    with pytest.raises(ValueError, match="forbidden"):
        CounterMetric("bad_metric", "Bad", ("task_id",))

    c = CounterMetric("ok_metric", "Ok", ("status",))
    with pytest.raises(ValueError, match="forbidden"):
        c.inc(1.0, {"task_id": "tsk_1"})
    with pytest.raises(ValueError, match="128 chars"):
        c.inc(1.0, {"status": "x" * 129})
    with pytest.raises(ValueError, match="Expected labels"):
        c.inc(1.0, {"wrong": "done"})
    with pytest.raises(ValueError, match="non-negative"):
        c.inc(-1.0, {"status": "done"})


def test_gauge_set_and_histogram_samples() -> None:
    g = GaugeMetric("clients", "Clients")
    assert g.set(5.0) == 5.0
    assert g.get() == 5.0
    h = HistogramMetric("latency", "Latency")
    h.observe(-3.0)
    h.observe(0.4)
    assert h.get_samples() == (0.0, 0.4)
