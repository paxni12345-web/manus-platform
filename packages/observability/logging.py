"""Structured JSON/console logger with contextvar injection and secret scrubbing.

Callers: packages/observability/__init__.py, middleware, and runtime packages.
Constraints: Imports only context/config/stdlib and optional structlog; < 250 LOC.
"""

from __future__ import annotations

import functools
import importlib
import json
import logging as stdlib_logging
import re
import sys
import threading
from collections.abc import Iterable, Mapping, MutableMapping
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any, Final

from packages.observability.context import get_context

if TYPE_CHECKING:
    from packages.config import Settings

REDACTED_MASK: Final[str] = "**********"
_SAFE_KEYS = frozenset(
    "tokens_in tokens_out cache_read_tokens cache_write_tokens "
    "max_tokens prompt_tokens completion_tokens total_tokens".split()
)
_SENSITIVE_PARTS = frozenset(
    "secret password passwd pwd token apikey authorization cookie cookies "
    "dsn credential credentials jwt bearer signature private".split()
)
_SENSITIVE_EXACT = frozenset(
    "api_key access_key secret_key private_key client_secret "
    "searxng_url database_url redis_url s3_secret_key sentry_dsn".split()
)
_SECRET_VALUE_RE = re.compile(
    r"(sk-ant-[\w-]{8,}|sk-[\w-]{16,}|AIza[\w-]{20,}|"
    r"gh[pousr]_[\w]{16,}|eyJ[\w-]+\.[\w-]+\.[\w-]+|(?i:Bearer)\s+[\w._-]{8,})"
)
_URL_CRED_RE = re.compile(r"([a-zA-Z][a-zA-Z0-9+.-]*://[^:/@\s]*:)([^@\s]+)(@)")
_LOCK = threading.Lock()
_REGISTERED_SECRETS: set[str] = set()


def _load_structlog() -> Any | None:
    try:
        return importlib.import_module("structlog")
    except ImportError:
        return None


def register_secret_values(values: Iterable[str]) -> None:
    """Register literal runtime secret strings so logs always redact them."""
    with _LOCK:
        _REGISTERED_SECRETS.update(
            v for v in values if isinstance(v, str) and len(v) >= 6
        )


def redact_text_secrets(text: str) -> str:
    """Scrub URL credentials, known API key patterns, and registered literals."""
    out = _SECRET_VALUE_RE.sub(
        REDACTED_MASK, _URL_CRED_RE.sub(rf"\1{REDACTED_MASK}\3", text)
    )
    with _LOCK:
        literals = tuple(sorted(_REGISTERED_SECRETS, key=len, reverse=True))
    for lit in literals:
        if lit in out:
            out = out.replace(lit, REDACTED_MASK)
    return out


def redact_sensitive_data(value: Any, *, key: str | None = None) -> Any:
    """Recursively mask sensitive keys and secret patterns in log structures."""
    if key is not None:
        low = key.strip().lower()
        if low not in _SAFE_KEYS and (
            low in _SENSITIVE_EXACT
            or {p for p in re.split(r"[-_.\s]+", low) if p} & _SENSITIVE_PARTS
        ):
            return REDACTED_MASK
    if isinstance(value, str):
        return redact_text_secrets(value)
    if isinstance(value, Mapping):
        return {str(k): redact_sensitive_data(v, key=str(k)) for k, v in value.items()}
    if isinstance(value, list | tuple | set):
        seq = [redact_sensitive_data(item) for item in value]
        return tuple(seq) if isinstance(value, tuple) else seq
    return value


def inject_context_processor(
    _: Any, __: str, event_dict: MutableMapping[str, Any]
) -> MutableMapping[str, Any]:
    """Structlog processor injecting active ContextVar correlation fields."""
    for key, val in get_context().items():
        event_dict.setdefault(key, val)
    return event_dict


def redact_secrets_processor(
    _: Any, __: str, event_dict: MutableMapping[str, Any]
) -> MutableMapping[str, Any]:
    """Structlog processor masking credentials and secrets in event dicts."""
    for key in list(event_dict):
        event_dict[key] = redact_sensitive_data(event_dict[key], key=str(key))
    return event_dict


def _build_payload(record: stdlib_logging.LogRecord) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "timestamp": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
        "level": record.levelname.lower(),
        "logger": record.name,
        "event": redact_text_secrets(record.getMessage()),
        **get_context(),
    }
    if isinstance(extra := getattr(record, "structured_fields", None), Mapping):
        for k, v in extra.items():
            payload[str(k)] = redact_sensitive_data(v, key=str(k))
    if record.exc_info:
        exc_txt = stdlib_logging.Formatter().formatException(record.exc_info)
        payload["exception"] = redact_text_secrets(exc_txt)
    return payload


class JsonLogFormatter(stdlib_logging.Formatter):
    """JSON line formatter with ContextVar injection and secret scrubbing."""

    def format(self, record: stdlib_logging.LogRecord) -> str:
        return json.dumps(_build_payload(record), default=str, ensure_ascii=False)


class ConsoleLogFormatter(stdlib_logging.Formatter):
    """Readable console formatter sharing ContextVar and secret scrubbing."""

    def format(self, record: stdlib_logging.LogRecord) -> str:
        d = _build_payload(record)
        skip = {"timestamp", "level", "logger", "event"}
        rest = " ".join(f"{k}={v}" for k, v in d.items() if k not in skip)
        msg = f"{d['timestamp']} [{d['level']}] {d['logger']}: {d['event']}"
        return f"{msg} {rest}".strip()


class StructuredLogger:
    """Facade unifying structlog and stdlib kwargs logging (`event, **fields`)."""

    def __init__(self, logger: Any, *, bound: Mapping[str, Any] | None = None) -> None:
        self._logger, self._bound = logger, dict(bound or {})

    def bind(self, **kwargs: Any) -> StructuredLogger:
        """Return a child logger with persistently bound fields."""
        return StructuredLogger(self._logger, bound={**self._bound, **kwargs})

    def unbind(self, *keys: str) -> StructuredLogger:
        """Return a child logger without named bound fields."""
        rem = {k: v for k, v in self._bound.items() if k not in keys}
        return StructuredLogger(self._logger, bound=rem)

    def _emit(self, level: str, event: str, *args: Any, **kwargs: Any) -> None:
        clean = redact_sensitive_data({**self._bound, **kwargs})
        text = redact_text_secrets(event % args if args else event)
        if hasattr(self._logger, "bind") and _load_structlog() is not None:
            getattr(self._logger, level)(text, **clean)
            return
        lvl = getattr(stdlib_logging, level.upper(), stdlib_logging.INFO)
        exc_info = clean.pop("exc_info", level == "exception")
        self._logger.log(
            lvl, text, exc_info=exc_info or None, extra={"structured_fields": clean}
        )

    def debug(self, event: str, *args: Any, **kwargs: Any) -> None:
        self._emit("debug", event, *args, **kwargs)

    def info(self, event: str, *args: Any, **kwargs: Any) -> None:
        self._emit("info", event, *args, **kwargs)

    def warning(self, event: str, *args: Any, **kwargs: Any) -> None:
        self._emit("warning", event, *args, **kwargs)

    def error(self, event: str, *args: Any, **kwargs: Any) -> None:
        self._emit("error", event, *args, **kwargs)

    def exception(self, event: str, *args: Any, **kwargs: Any) -> None:
        self._emit("exception", event, *args, **kwargs)

    def critical(self, event: str, *args: Any, **kwargs: Any) -> None:
        self._emit("critical", event, *args, **kwargs)


def configure_logging(
    level: str | None = None,
    log_format: str | None = None,
    *,
    settings: Settings | None = None,
    stream: Any = None,
    extra_secrets: Iterable[str] | None = None,
) -> None:
    """Configure root stdlib + optional structlog logging with secret scrubbing."""
    if settings is not None:
        register_secret_values(settings.secrets_bundle().non_empty_values())
    else:
        try:
            sec = importlib.import_module("packages.config.secrets")
            register_secret_values(sec.SecretsConfig.from_env().non_empty_values())
        except Exception:  # noqa: S110
            pass
    if extra_secrets is not None:
        register_secret_values(extra_secrets)

    lvl_name = level or (settings.observability.log_level if settings else "INFO")
    fmt_name = log_format or (settings.observability.log_format if settings else "json")
    use_console = fmt_name.lower() == "console"
    num_lvl = getattr(stdlib_logging, lvl_name.upper(), stdlib_logging.INFO)
    target = stream or sys.stdout
    handler = stdlib_logging.StreamHandler(target)
    handler.setFormatter(ConsoleLogFormatter() if use_console else JsonLogFormatter())
    stdlib_logging.basicConfig(level=num_lvl, handlers=[handler], force=True)

    if (sl := _load_structlog()) is None:
        return
    dump = functools.partial(json.dumps, default=str, ensure_ascii=False)
    ps = sl.processors
    rend = sl.dev.ConsoleRenderer() if use_console else ps.JSONRenderer(serializer=dump)
    procs = [
        sl.contextvars.merge_contextvars,
        inject_context_processor,
        ps.add_log_level,
        ps.TimeStamper(fmt="iso", utc=True),
        redact_secrets_processor,
        rend,
    ]
    sl.configure(
        processors=procs,
        wrapper_class=sl.make_filtering_bound_logger(num_lvl),
        logger_factory=sl.PrintLoggerFactory(file=target),
        cache_logger_on_first_use=False,
    )


def get_logger(name: str = "manus") -> StructuredLogger:
    """Return a StructuredLogger wrapping structlog when installed or stdlib JSON."""
    sl = _load_structlog()
    raw = sl.get_logger(name) if sl else stdlib_logging.getLogger(name)
    return StructuredLogger(raw)
