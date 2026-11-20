"""Public observability facade configuring logging, tracing, metrics, and Sentry.

Callers: apps/api/main.py, apps/worker/main.py, and runtime instrumentation.
Constraints: Zero packages.db imports; exports setup_observability & helpers; < 250 LOC.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from packages.observability.context import (
    ObservabilityContext,
    bind,
    bind_context,
    clear_context,
    ensure_request_id,
    get_context,
    get_context_snapshot,
    get_request_id,
    get_step_id,
    get_task_id,
    get_trace_id,
    get_user_id,
    request_id_var,
    set_request_id,
    set_step_id,
    set_task_id,
    set_trace_id,
    set_user_id,
    step_id_var,
    task_id_var,
    trace_id_var,
    user_id_var,
)
from packages.observability.cost_tracker import (
    BudgetExceededError,
    BudgetThresholdEvent,
    CostStatus,
    CostTracker,
)
from packages.observability.fastapi_middleware import (
    ObservabilityMiddleware,
    install_observability_middleware,
)
from packages.observability.health import (
    CheckResult,
    ReadinessCheckRegistry,
    ReadinessRegistry,
    ReadinessReport,
)
from packages.observability.logging import (
    StructuredLogger,
    configure_logging,
    get_logger,
    redact_sensitive_data,
    redact_text_secrets,
)
from packages.observability.metrics import (
    MetricsRegistry,
    configure_metrics,
    get_metrics,
    metrics,
    record_llm_cost,
    record_llm_tokens,
    record_sandbox_create,
    record_step_duration,
    record_task_duration,
    record_task_status,
    render_prometheus_text,
)
from packages.observability.sentry import (
    capture_exception,
    capture_message,
    init_sentry,
    scrub_sentry_event,
)
from packages.observability.tracing import (
    SpanRecord,
    bind_trace_from_carrier,
    configure_tracing,
    extract_trace_context,
    get_current_span,
    get_current_span_id,
    get_current_trace_id,
    get_tracer,
    inject_trace_context,
    start_span,
    traced,
)

if TYPE_CHECKING:
    from packages.config import Settings

__all__ = [
    "BudgetExceededError",
    "BudgetThresholdEvent",
    "CheckResult",
    "CostStatus",
    "CostTracker",
    "MetricsRegistry",
    "ObservabilityBundle",
    "ObservabilityContext",
    "ObservabilityMiddleware",
    "ReadinessCheckRegistry",
    "ReadinessRegistry",
    "ReadinessReport",
    "SpanRecord",
    "StructuredLogger",
    "bind",
    "bind_context",
    "bind_trace_from_carrier",
    "capture_exception",
    "capture_message",
    "clear_context",
    "configure_logging",
    "configure_metrics",
    "configure_tracing",
    "ensure_request_id",
    "extract_trace_context",
    "get_context",
    "get_context_snapshot",
    "get_current_span",
    "get_current_span_id",
    "get_current_trace_id",
    "get_logger",
    "get_metrics",
    "get_request_id",
    "get_step_id",
    "get_task_id",
    "get_trace_id",
    "get_tracer",
    "get_user_id",
    "init_sentry",
    "inject_trace_context",
    "install_observability_middleware",
    "metrics",
    "record_llm_cost",
    "record_llm_tokens",
    "record_sandbox_create",
    "record_step_duration",
    "record_task_duration",
    "record_task_status",
    "redact_sensitive_data",
    "redact_text_secrets",
    "render_prometheus_text",
    "request_id_var",
    "scrub_sentry_event",
    "set_request_id",
    "set_step_id",
    "set_task_id",
    "set_trace_id",
    "set_user_id",
    "setup_observability",
    "start_span",
    "step_id_var",
    "task_id_var",
    "trace_id_var",
    "traced",
    "user_id_var",
]


@dataclass(frozen=True, slots=True)
class ObservabilityBundle:
    """Configured runtime handles returned by `setup_observability()`."""

    logger: StructuredLogger
    metrics: MetricsRegistry
    cost_tracker: CostTracker
    readiness: ReadinessCheckRegistry
    tracing_enabled: bool
    sentry_enabled: bool


def setup_observability(
    settings: Settings | None = None,
    *,
    service_name: str = "manus-platform",
    log_level: str | None = None,
    log_format: str | None = None,
    otlp_endpoint: str | None = None,
    sentry_dsn: str | None = None,
    use_prometheus: bool = True,
) -> ObservabilityBundle:
    """Initialize logging, tracing, metrics, Sentry, and default trackers once."""
    resolved = settings
    if resolved is None:
        try:
            from packages.config import get_settings

            resolved = get_settings()
        except Exception:  # noqa: S110
            resolved = None

    configure_logging(level=log_level, log_format=log_format, settings=resolved)
    tracing_ok = configure_tracing(
        service_name=service_name, otlp_endpoint=otlp_endpoint, settings=resolved
    )
    metrics_reg = configure_metrics(use_prometheus=use_prometheus)
    sentry_ok = init_sentry(dsn=sentry_dsn, settings=resolved)
    return ObservabilityBundle(
        logger=get_logger(service_name),
        metrics=metrics_reg,
        cost_tracker=CostTracker(),
        readiness=ReadinessCheckRegistry(),
        tracing_enabled=tracing_ok,
        sentry_enabled=sentry_ok,
    )
