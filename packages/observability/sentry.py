"""Optional Sentry SDK integration with PII/secret scrubbing and context tags.

Callers: packages/observability/__init__.py, apps/api, apps/worker.
Constraints: Imports logging/context/config and optional sentry_sdk only; < 250 LOC.
"""

from __future__ import annotations

import importlib
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Final

from packages.observability.context import get_context
from packages.observability.logging import (
    REDACTED_MASK,
    redact_sensitive_data,
    redact_text_secrets,
)

if TYPE_CHECKING:
    from packages.config import Settings

_TAG_KEYS: Final[tuple[str, ...]] = (
    "request_id",
    "task_id",
    "step_id",
    "user_id",
    "trace_id",
)
_SCRUB_HEADERS: Final[frozenset[str]] = frozenset(
    "authorization cookie set-cookie x-api-key x-sandbox-token "
    "proxy-authorization".split()
)
_PII_USER_KEYS: Final[frozenset[str]] = frozenset(
    "email ip_address username name".split()
)
_SENTRY_ACTIVE = False


def _load_sentry() -> Any | None:
    try:
        return importlib.import_module("sentry_sdk")
    except ImportError:
        return None


def scrub_sentry_event(
    event: dict[str, Any], hint: Mapping[str, Any] | None = None
) -> dict[str, Any]:
    """Scrub secrets/PII from a Sentry event and attach active correlation tags."""
    del hint
    tags = dict(event.get("tags") or {})
    ctx = get_context()
    for key in _TAG_KEYS:
        if val := ctx.get(key):
            tags.setdefault(key, val)
    if tags:
        event["tags"] = tags

    if isinstance(req := event.get("request"), dict):
        if isinstance(headers := req.get("headers"), Mapping):
            req["headers"] = {
                k: (
                    REDACTED_MASK
                    if str(k).lower() in _SCRUB_HEADERS
                    else redact_sensitive_data(v, key=str(k))
                )
                for k, v in headers.items()
            }
        for field_name in ("data", "query_string", "cookies", "env"):
            if field_name in req:
                req[field_name] = redact_sensitive_data(req[field_name], key=field_name)

    if isinstance(user := event.get("user"), dict):
        for pii_key in _PII_USER_KEYS:
            if pii_key in user:
                user[pii_key] = REDACTED_MASK
    elif uid := ctx.get("user_id"):
        event["user"] = {"id": uid}

    if isinstance(msg := event.get("message"), str):
        event["message"] = redact_text_secrets(msg)
    if isinstance(logentry := event.get("logentry"), dict) and isinstance(
        log_msg := logentry.get("message"), str
    ):
        logentry["message"] = redact_text_secrets(log_msg)
    if "extra" in event:
        event["extra"] = redact_sensitive_data(event["extra"])
    if isinstance(exc := event.get("exception"), dict):
        for val in exc.get("values") or ():
            if isinstance(val, dict) and isinstance(vtxt := val.get("value"), str):
                val["value"] = redact_text_secrets(vtxt)
    return event


def before_send(
    event: dict[str, Any], hint: Mapping[str, Any] | None = None
) -> dict[str, Any]:
    """Sentry `before_send` hook delegating to `scrub_sentry_event`."""
    return scrub_sentry_event(event, hint)


def init_sentry(
    dsn: str | None = None,
    *,
    environment: str | None = None,
    release: str | None = None,
    traces_sample_rate: float = 0.0,
    settings: Settings | None = None,
) -> bool:
    """Initialize Sentry when `sentry_sdk` and a non-empty DSN are available."""
    global _SENTRY_ACTIVE
    resolved_dsn = (dsn or "").strip()
    if not resolved_dsn and settings is not None:
        raw_secret = settings.observability.sentry_dsn
        if raw_secret is not None:
            resolved_dsn = raw_secret.get_secret_value().strip()
    if not resolved_dsn:
        _SENTRY_ACTIVE = False
        return False
    sentry = _load_sentry()
    if sentry is None:
        _SENTRY_ACTIVE = False
        return False
    env = environment or (str(settings.app_env) if settings else "development")
    sentry.init(
        dsn=resolved_dsn,
        environment=env,
        release=release,
        traces_sample_rate=traces_sample_rate,
        send_default_pii=False,
        before_send=before_send,
    )
    _SENTRY_ACTIVE = True
    return True


def is_sentry_enabled() -> bool:
    """Return True if Sentry SDK was initialized with an active DSN."""
    return _SENTRY_ACTIVE


def capture_exception(exc: BaseException, **extra_tags: str) -> str | None:
    """Capture an exception to Sentry with active context tags when enabled."""
    sentry = _load_sentry()
    if not _SENTRY_ACTIVE or sentry is None:
        return None
    with sentry.push_scope() as scope:
        for k, v in {**get_context(), **extra_tags}.items():
            scope.set_tag(k, v)
        return str(sentry.capture_exception(exc))


def capture_message(
    message: str, *, level: str = "info", **extra_tags: str
) -> str | None:
    """Capture a scrubbed message to Sentry with active context tags when enabled."""
    sentry = _load_sentry()
    if not _SENTRY_ACTIVE or sentry is None:
        return None
    with sentry.push_scope() as scope:
        for k, v in {**get_context(), **extra_tags}.items():
            scope.set_tag(k, v)
        return str(sentry.capture_message(redact_text_secrets(message), level=level))


__all__ = (
    "before_send",
    "capture_exception",
    "capture_message",
    "init_sentry",
    "is_sentry_enabled",
    "scrub_sentry_event",
)
