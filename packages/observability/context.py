"""Async-safe ContextVar bindings for request, task, step, user, and trace IDs.

Callers: packages/observability/*, apps/api/middleware/*, and apps/worker/*.
Constraints: Zero packages.db imports; copy-on-write isolation across asyncio tasks.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar, Token
from dataclasses import dataclass, field
from typing import Any, Final

from packages.contracts.common import new_ulid

request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)
task_id_var: ContextVar[str | None] = ContextVar("task_id", default=None)
step_id_var: ContextVar[str | None] = ContextVar("step_id", default=None)
user_id_var: ContextVar[str | None] = ContextVar("user_id", default=None)
trace_id_var: ContextVar[str | None] = ContextVar("trace_id", default=None)
_extra_var: ContextVar[dict[str, str] | None] = ContextVar("obs_extra", default=None)

_CORE_VARS: Final[tuple[tuple[str, ContextVar[str | None]], ...]] = (
    ("request_id", request_id_var),
    ("task_id", task_id_var),
    ("step_id", step_id_var),
    ("user_id", user_id_var),
    ("trace_id", trace_id_var),
)
_UNSET: Final[object] = object()


@dataclass(frozen=True, slots=True)
class ObservabilityContext:
    """Immutable snapshot of active correlation IDs and bound extras."""

    request_id: str | None = None
    task_id: str | None = None
    step_id: str | None = None
    user_id: str | None = None
    trace_id: str | None = None
    extra: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, str]:
        """Return active non-empty fields merged with bound extra attributes."""
        out: dict[str, str] = dict(self.extra)
        for key in ("request_id", "task_id", "step_id", "user_id", "trace_id"):
            val = getattr(self, key)
            if isinstance(val, str) and val:
                out[key] = val
        return out


def _norm(val: Any) -> str | None:
    if val is None:
        return None
    text = str(val).strip()
    return text or None


def get_request_id() -> str | None:
    """Return active request correlation ID or None."""
    return request_id_var.get()


def set_request_id(request_id: str | None) -> Token[str | None]:
    """Bind request_id in the current contextvar scope and return its reset token."""
    return request_id_var.set(_norm(request_id))


def ensure_request_id(request_id: str | None = None) -> str:
    """Resolve explicit/active request_id or generate a fresh ULID request ID."""
    resolved = _norm(request_id) or request_id_var.get() or new_ulid()
    request_id_var.set(resolved)
    return resolved


def get_task_id() -> str | None:
    """Return active task ID or None."""
    return task_id_var.get()


def set_task_id(task_id: str | None) -> Token[str | None]:
    """Bind task_id in the current contextvar scope and return its reset token."""
    return task_id_var.set(_norm(task_id))


def get_step_id() -> str | None:
    """Return active step ID or None."""
    return step_id_var.get()


def set_step_id(step_id: str | None) -> Token[str | None]:
    """Bind step_id in the current contextvar scope and return its reset token."""
    return step_id_var.set(_norm(step_id))


def get_user_id() -> str | None:
    """Return active user ID or None."""
    return user_id_var.get()


def set_user_id(user_id: str | None) -> Token[str | None]:
    """Bind user_id in the current contextvar scope and return its reset token."""
    return user_id_var.set(_norm(user_id))


def get_trace_id() -> str | None:
    """Return active trace ID or None."""
    return trace_id_var.get()


def set_trace_id(trace_id: str | None) -> Token[str | None]:
    """Bind trace_id in the current contextvar scope and return its reset token."""
    return trace_id_var.set(_norm(trace_id))


def get_context() -> dict[str, str]:
    """Return a dict of all currently bound non-empty correlation fields."""
    out: dict[str, str] = dict(_extra_var.get() or {})
    for key, var in _CORE_VARS:
        val = var.get()
        if isinstance(val, str) and val:
            out[key] = val
    return out


def get_context_snapshot() -> ObservabilityContext:
    """Return an immutable ObservabilityContext snapshot of current bindings."""
    return ObservabilityContext(
        request_id=request_id_var.get(),
        task_id=task_id_var.get(),
        step_id=step_id_var.get(),
        user_id=user_id_var.get(),
        trace_id=trace_id_var.get(),
        extra=dict(_extra_var.get() or {}),
    )


def clear_context() -> None:
    """Reset all correlation contextvars and extra bindings to None."""
    for _, var in _CORE_VARS:
        var.set(None)
    _extra_var.set(None)


def apply_context(
    values: Mapping[str, Any],
) -> list[tuple[ContextVar[Any], Token[Any]]]:
    """Bind a mapping of core/extra context keys and return reset tokens."""
    tokens: list[tuple[ContextVar[Any], Token[Any]]] = []
    core_map = dict(_CORE_VARS)
    extras = dict(_extra_var.get() or {})
    extra_changed = False
    for key, val in values.items():
        if key in core_map:
            var = core_map[key]
            tokens.append((var, var.set(_norm(val))))
        else:
            extra_changed = True
            norm_val = _norm(val)
            if norm_val is None:
                extras.pop(key, None)
            else:
                extras[key] = norm_val
    if extra_changed:
        tokens.append((_extra_var, _extra_var.set(extras or None)))
    return tokens


@contextmanager
def bind_context(
    *,
    request_id: Any = _UNSET,
    task_id: Any = _UNSET,
    step_id: Any = _UNSET,
    user_id: Any = _UNSET,
    trace_id: Any = _UNSET,
    **extra: Any,
) -> Iterator[dict[str, str]]:
    """Temporarily bind correlation IDs/extras and restore prior scope on exit."""
    updates: dict[str, Any] = dict(extra)
    named = (
        ("request_id", request_id),
        ("task_id", task_id),
        ("step_id", step_id),
        ("user_id", user_id),
        ("trace_id", trace_id),
    )
    for key, val in named:
        if val is not _UNSET:
            updates[key] = val
    tokens = apply_context(updates)
    try:
        yield get_context()
    finally:
        for var, tok in reversed(tokens):
            var.reset(tok)


bind = bind_context

__all__ = (
    "ObservabilityContext bind bind_context clear_context apply_context "
    "ensure_request_id get_context get_context_snapshot get_request_id "
    "get_step_id get_task_id get_trace_id get_user_id request_id_var "
    "set_request_id set_step_id set_task_id set_trace_id set_user_id "
    "step_id_var task_id_var trace_id_var user_id_var"
).split()
