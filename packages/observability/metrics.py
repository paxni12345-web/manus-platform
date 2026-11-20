"""Low-cardinality metrics registry with Prometheus exposition export."""

from __future__ import annotations

import importlib
import threading
from collections.abc import Mapping
from decimal import Decimal
from typing import Any, Final

_FORBIDDEN_LABELS: Final = frozenset(
    "task_id step_id user_id request_id trace_id span_id "
    "session_id email prompt url path query".split()
)
_DEFAULT_BUCKETS = (0.05, 0.1, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0, 60.0, 300.0, 1800.0)
_MAX_SERIES: Final[int] = 500
_Labels = Mapping[str, str] | None


def _norm_labels(
    expected: tuple[str, ...], labels: _Labels
) -> tuple[tuple[str, str], ...]:
    provided = {str(k): str(v) for k, v in (labels or {}).items()}
    for key, val in provided.items():
        if key.lower() in _FORBIDDEN_LABELS:
            raise ValueError(f"High-cardinality metric label '{key}' is forbidden")
        if len(val) > 128:
            raise ValueError(f"Metric label value for '{key}' exceeds 128 chars")
    if set(provided) != set(expected):
        raise ValueError(f"Expected labels {expected}, got {tuple(sorted(provided))}")
    return tuple((k, provided[k]) for k in expected)


def _lbl_sfx(key: tuple[tuple[str, str], ...]) -> str:
    return "{" + ",".join(f'{k}="{v}"' for k, v in key) + "}" if key else ""


def _hdr(m: _BaseMetric) -> list[str]:
    return [f"# HELP {m.name} {m.description}", f"# TYPE {m.name} {m.kind}"]


class _BaseMetric:
    kind = "counter"

    def __init__(self, name: str, desc: str, labelnames: tuple[str, ...] = ()) -> None:
        for lbl in labelnames:
            if lbl.lower() in _FORBIDDEN_LABELS:
                raise ValueError(f"High-cardinality metric label '{lbl}' is forbidden")
        self.name, self.description, self.labelnames = name, desc, labelnames
        self._lock = threading.Lock()
        self._prom_obj: Any = None

    def _tgt(self, key: tuple[tuple[str, str], ...]) -> Any:
        p = self._prom_obj
        return p.labels(**dict(key)) if (p is not None and key) else p

    def _guard_cap(self, store: dict[Any, Any], key: Any) -> None:
        if key not in store and len(store) >= _MAX_SERIES:
            raise ValueError(f"Cardinality limit exceeded for '{self.name}'")


class _ScalarMetric(_BaseMetric):
    def __init__(self, name: str, desc: str, labelnames: tuple[str, ...] = ()) -> None:
        super().__init__(name, desc, labelnames)
        self._values: dict[tuple[tuple[str, str], ...], float] = {}

    def _add(self, delta: float, labels: _Labels = None) -> float:
        key = _norm_labels(self.labelnames, labels)
        with self._lock:
            self._guard_cap(self._values, key)
            val = self._values.get(key, 0.0) + delta
            self._values[key] = val
        if (tgt := self._tgt(key)) is not None:
            tgt.inc(delta)
        return val

    def get(self, labels: _Labels = None) -> float:
        with self._lock:
            return self._values.get(_norm_labels(self.labelnames, labels), 0.0)

    def render_lines(self) -> list[str]:
        with self._lock:
            items = list(self._values.items())
        return _hdr(self) + [f"{self.name}{_lbl_sfx(k)} {v}" for k, v in items]

    def reset(self) -> None:
        with self._lock:
            self._values.clear()


class CounterMetric(_ScalarMetric):
    """Monotonic numeric counter supporting bounded label tuples."""

    kind = "counter"

    def inc(self, amount: float = 1.0, labels: _Labels = None) -> float:
        if amount < 0:
            raise ValueError("Counter increment must be non-negative")
        return self._add(float(amount), labels)


class GaugeMetric(_ScalarMetric):
    """Numeric gauge supporting `inc`, `dec`, and `set`."""

    kind = "gauge"

    def set(self, value: float, labels: _Labels = None) -> float:
        key = _norm_labels(self.labelnames, labels)
        with self._lock:
            self._values[key] = float(value)
        if (tgt := self._tgt(key)) is not None:
            tgt.set(float(value))
        return float(value)

    def inc(self, amount: float = 1.0, labels: _Labels = None) -> float:
        return self._add(float(amount), labels)

    def dec(self, amount: float = 1.0, labels: _Labels = None) -> float:
        return self._add(-float(amount), labels)


class HistogramMetric(_BaseMetric):
    """Latency/duration histogram tracking count, sum, and bucket samples."""

    kind = "histogram"
    buckets = _DEFAULT_BUCKETS

    def __init__(self, name: str, desc: str, labelnames: tuple[str, ...] = ()) -> None:
        super().__init__(name, desc, labelnames)
        self._data: dict[tuple[tuple[str, str], ...], list[float]] = {}

    def observe(self, value: float, labels: _Labels = None) -> None:
        val, key = max(0.0, float(value)), _norm_labels(self.labelnames, labels)
        with self._lock:
            self._guard_cap(self._data, key)
            self._data.setdefault(key, []).append(val)
        if (tgt := self._tgt(key)) is not None:
            tgt.observe(val)

    def get_samples(self, labels: _Labels = None) -> tuple[float, ...]:
        with self._lock:
            return tuple(self._data.get(_norm_labels(self.labelnames, labels), ()))

    def render_lines(self) -> list[str]:
        with self._lock:
            items = [(k, list(v)) for k, v in self._data.items()]
        out = _hdr(self)
        for key, s in items:
            sfx = _lbl_sfx(key)
            out.append(f"{self.name}_count{sfx} {len(s)}")
            out.append(f"{self.name}_sum{sfx} {sum(s)}")
        return out

    def reset(self) -> None:
        with self._lock:
            self._data.clear()


class MetricsRegistry:
    """Central registry holding Manus runtime metrics with cardinality guards."""

    def __init__(self, *, bind_prometheus: bool = False) -> None:
        C, G, H = CounterMetric, GaugeMetric, HistogramMetric
        self.tasks_total = C("tasks_total", "Tasks", ("status",))
        self.task_duration = H("task_duration", "Task s")
        self.step_duration = H("step_duration", "Step s", ("tool",))
        self.llm_tokens = C("llm_tokens", "Tokens", ("model", "kind"))
        self.llm_cost_usd = C("llm_cost_usd", "LLM spend USD")
        self.sandbox_create_seconds = H("sandbox_create_seconds", "Sandbox")
        self.sse_clients = G("sse_clients", "Active SSE clients")
        self._all: tuple[Any, ...] = tuple(vars(self).values())
        if bind_prometheus:
            self.bind_prometheus()

    def bind_prometheus(self) -> bool:
        """Attach optional `prometheus_client` collectors if installed."""
        try:
            p = importlib.import_module("prometheus_client")
        except ImportError:
            return False
        attrs = {"counter": "Counter", "gauge": "Gauge", "histogram": "Histogram"}
        for m in self._all:
            if m._prom_obj is None:
                cls = getattr(p, attrs[m.kind])
                try:
                    m._prom_obj = cls(m.name, m.description, labelnames=m.labelnames)
                except ValueError:
                    pass
        return True

    def render_text(self) -> str:
        """Render current metrics in Prometheus text exposition format."""
        return "\n".join(ln for m in self._all for ln in m.render_lines()) + "\n"

    def reset(self) -> None:
        for m in self._all:
            m.reset()


metrics = MetricsRegistry()


def get_metrics() -> MetricsRegistry:
    return metrics


def configure_metrics(*, use_prometheus: bool = True) -> MetricsRegistry:
    if use_prometheus:
        metrics.bind_prometheus()
    return metrics


def record_task_status(status: str) -> float:
    return metrics.tasks_total.inc(1.0, {"status": status})


def record_task_duration(seconds: float) -> None:
    metrics.task_duration.observe(seconds)


def record_step_duration(tool: str, seconds: float) -> None:
    metrics.step_duration.observe(seconds, {"tool": tool})


def record_llm_tokens(model: str, kind: str, count: int) -> float:
    return metrics.llm_tokens.inc(float(count), {"model": model, "kind": kind})


def record_llm_cost(cost_usd: float | Decimal) -> float:
    return metrics.llm_cost_usd.inc(float(cost_usd))


def record_sandbox_create(seconds: float) -> None:
    metrics.sandbox_create_seconds.observe(seconds)


def track_sse_client(delta: int) -> float:
    return metrics.sse_clients.inc(float(delta))


def render_prometheus_text() -> str:
    return metrics.render_text()


def reset_metrics() -> None:
    metrics.reset()
