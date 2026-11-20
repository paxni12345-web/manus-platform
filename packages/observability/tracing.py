"""Distributed tracing setup, sync/async @traced spans, and traceparent helpers."""

from __future__ import annotations

import functools
import importlib
import inspect
import re
import secrets
import threading
import time
from collections.abc import Callable, Iterator, Mapping, MutableMapping
from contextlib import contextmanager, nullcontext
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Protocol, overload

from packages.observability.context import get_context, get_trace_id, trace_id_var

if TYPE_CHECKING:
    from packages.config import Settings

_SPAN_LOCK = threading.Lock()
_FINISHED_SPANS: list[SpanRecord] = []
_CURRENT_SPAN: ContextVar[SpanRecord | None] = ContextVar("obs_span", default=None)
_OTEL_CONFIGURED = False
_TP_RE = re.compile(r"^[0-9a-f]{2}-([0-9a-f]{32})-([0-9a-f]{16})-[0-9a-f]{2}$", re.I)
_OTLP_MOD = "opentelemetry.exporter.otlp.proto.http.trace_exporter"
_Attrs = Mapping[str, Any] | None
_MutAttrs = MutableMapping[str, Any] | None


class _Wrap(Protocol):
    def __call__[**P, R](self, func: Callable[P, R]) -> Callable[P, R]: ...


def _otel_trace() -> Any | None:
    try:
        return importlib.import_module("opentelemetry.trace")
    except ImportError:
        return None


@dataclass(slots=True)
class SpanRecord:
    """In-process span representation used standalone and alongside OpenTelemetry."""

    name: str
    trace_id: str
    span_id: str
    parent_span_id: str | None = None
    start_ns: int = field(default_factory=time.perf_counter_ns)
    end_ns: int | None = None
    status: str = "ok"
    error_type: str | None = None
    error_message: str | None = None
    attributes: dict[str, Any] = field(default_factory=dict)
    events: list[dict[str, Any]] = field(default_factory=list)
    _otel_span: Any = field(default=None, repr=False)

    @property
    def duration_ms(self) -> float:
        end = self.end_ns if self.end_ns is not None else time.perf_counter_ns()
        return round((end - self.start_ns) / 1_000_000.0, 4)

    def _otel(self, method: str, *args: Any, **kw: Any) -> None:
        if self._otel_span is not None and hasattr(self._otel_span, method):
            getattr(self._otel_span, method)(*args, **kw)

    def set_attribute(self, key: str, value: Any) -> None:
        self.attributes[key] = value
        self._otel("set_attribute", key, value)

    def add_event(self, name: str, attributes: _Attrs = None) -> None:
        attrs = dict(attributes or {})
        self.events.append({"name": name, "attributes": attrs})
        self._otel("add_event", name, attributes=attrs)

    def record_exception(self, exc: BaseException) -> None:
        self.status, self.error_type = "error", type(exc).__name__
        self.error_message = str(exc)
        self._otel("record_exception", exc)

    def set_status(self, status: str, description: str | None = None) -> None:
        self.status = status
        self.error_message = description or self.error_message

    def finish(self) -> None:
        if self.end_ns is not None:
            return
        self.end_ns = time.perf_counter_ns()
        with _SPAN_LOCK:
            _FINISHED_SPANS.append(self)
            del _FINISHED_SPANS[: max(0, len(_FINISHED_SPANS) - 1000)]


def get_current_span() -> SpanRecord | None:
    return _CURRENT_SPAN.get()


def get_current_trace_id() -> str | None:
    return s.trace_id if (s := _CURRENT_SPAN.get()) is not None else get_trace_id()


def get_current_span_id() -> str | None:
    return s.span_id if (s := _CURRENT_SPAN.get()) is not None else None


def get_finished_spans() -> list[SpanRecord]:
    with _SPAN_LOCK:
        return list(_FINISHED_SPANS)


def clear_finished_spans() -> None:
    with _SPAN_LOCK:
        _FINISHED_SPANS.clear()


def extract_trace_context(carrier: _Attrs) -> tuple[str | None, str | None]:
    """Extract `(trace_id, parent_span_id)` from headers or queue envelopes."""
    low = {str(k).lower(): v for k, v in (carrier or {}).items()}
    tp = low.get("traceparent")
    if isinstance(tp, str) and (m := _TP_RE.match(tp.strip())):
        return m.group(1).lower(), m.group(2).lower()
    raw = low.get("x-trace-id") or low.get("trace_id")
    return (raw.strip(), None) if isinstance(raw, str) and raw.strip() else (None, None)


def inject_trace_context(carrier: _MutAttrs = None) -> dict[str, Any]:
    """Inject active `traceparent` and `trace_id` fields into a carrier dict."""
    target: MutableMapping[str, Any] = carrier if carrier is not None else {}
    trace_id, span_id = get_current_trace_id(), get_current_span_id() or ("0" * 16)
    if trace_id:
        target["trace_id"] = trace_id
        if len(trace_id) == 32:
            target["traceparent"] = f"00-{trace_id}-{span_id}-01"
    return dict(target)


@contextmanager
def start_span(
    name: str,
    *,
    attributes: _Attrs = None,
    parent_trace_id: str | None = None,
    parent_span_id: str | None = None,
) -> Iterator[SpanRecord]:
    """Open a nested span, bind `trace_id`, and capture duration/exceptions."""
    parent = _CURRENT_SPAN.get()
    pt = parent.trace_id if parent else get_trace_id()
    tid = parent_trace_id or pt or secrets.token_hex(16)
    pid = parent_span_id or (parent.span_id if parent else None)
    attrs = {**get_context(), **dict(attributes or {})}
    otel = _otel_trace() if _OTEL_CONFIGURED else None
    tr = otel.get_tracer("manus") if otel is not None else None
    cm = tr.start_as_current_span(name, attributes=attrs) if tr is not None else None
    rec = SpanRecord(name, tid, secrets.token_hex(8), pid, attributes=attrs)
    with cm if cm is not None else nullcontext() as otel_span:
        rec._otel_span = otel_span
        s_tok, t_tok = _CURRENT_SPAN.set(rec), trace_id_var.set(tid)
        try:
            yield rec
        except BaseException as exc:
            rec.record_exception(exc)
            raise
        finally:
            rec.finish()
            trace_id_var.reset(t_tok)
            _CURRENT_SPAN.reset(s_tok)


@contextmanager
def bind_trace_from_carrier(
    carrier: _Attrs, *, span_name: str | None = None, attributes: _Attrs = None
) -> Iterator[SpanRecord]:
    """Extract trace context from headers/envelope and run inside a child span."""
    tid, pid = extract_trace_context(carrier)
    nm = span_name or "carrier.consume"
    with start_span(
        nm, attributes=attributes, parent_trace_id=tid, parent_span_id=pid
    ) as s:
        yield s


@overload
def traced[**P, R](fn: Callable[P, R]) -> Callable[P, R]: ...
@overload
def traced(fn: str | None = None, *, attributes: _Attrs = None) -> _Wrap: ...


def traced(fn: Any = None, *, attributes: _Attrs = None) -> Any:
    """Decorator wrapping sync or async functions inside a traced span."""
    span_name = fn if isinstance(fn, str) else None

    def decorator[**P, R](func: Callable[P, R]) -> Callable[P, R]:
        label = span_name or f"{func.__module__}.{func.__qualname__}"
        if inspect.iscoroutinefunction(func):

            @functools.wraps(func)
            async def _aw(*args: P.args, **kwargs: P.kwargs) -> Any:
                with start_span(label, attributes=attributes):
                    return await func(*args, **kwargs)

            return _aw  # type: ignore[return-value]

        @functools.wraps(func)
        def _sw(*args: P.args, **kwargs: P.kwargs) -> R:
            with start_span(label, attributes=attributes):
                return func(*args, **kwargs)

        return _sw

    return decorator(fn) if callable(fn) else decorator


def configure_tracing(
    service_name: str = "manus-agent",
    otlp_endpoint: str | None = None,
    *,
    settings: Settings | None = None,
    enabled: bool | None = None,
) -> bool:
    """Initialize optional OpenTelemetry TracerProvider; returns True if active."""
    global _OTEL_CONFIGURED
    _OTEL_CONFIGURED = False
    cfg_ep = settings.observability.otel_exporter_otlp_endpoint if settings else None
    ep = otlp_endpoint or (str(cfg_ep) if cfg_ep is not None else None)
    if not (bool(ep) if enabled is None else enabled) or _otel_trace() is None:
        return False
    imp = importlib.import_module
    try:
        r_info = {"service.name": service_name}
        res = imp("opentelemetry.sdk.resources").Resource.create(r_info)
        prov = imp("opentelemetry.sdk.trace").TracerProvider(resource=res)
        if ep:
            ex = imp(_OTLP_MOD).OTLPSpanExporter(endpoint=ep)
            bsp = imp("opentelemetry.sdk.trace.export").BatchSpanProcessor(ex)
            prov.add_span_processor(bsp)
        imp("opentelemetry.trace").set_tracer_provider(prov)
    except ImportError:
        return False
    _OTEL_CONFIGURED = True
    return True


def get_tracer(name: str = "manus") -> Any:
    """Return active OpenTelemetry tracer when configured or `start_span` fallback."""
    otel = _otel_trace() if _OTEL_CONFIGURED else None
    return otel.get_tracer(name) if otel is not None else start_span
