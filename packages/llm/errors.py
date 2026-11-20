"""Normalized LLM provider exception hierarchy and HTTP/SDK error mapper.

Callers: packages/llm/base.py, providers/*, retry.py, fallback_chain.py, and runtime.
Constraints: Imports only contracts/stdlib (zero SDK or DB dependencies); < 250 LOC.
"""

from __future__ import annotations

import asyncio
import re
from collections.abc import Mapping
from typing import Any, ClassVar, Final

from packages.contracts.common import JsonDict
from packages.contracts.errors import AppError, ErrorCode

_SECRET_RE: Final[re.Pattern[str]] = re.compile(
    r"(sk-ant-[\w-]+|sk-[\w-]{16,}|AIza[\w-]{20,}|Bearer\s+[\w.-]+)", re.I
)
_CTX_RE: Final[re.Pattern[str]] = re.compile(
    r"context_length_exceeded|maximum context length|prompt is too long|"
    r"input is too long|too many tokens|exceeds the context window|"
    r"exceeds the maximum number of tokens|input token count|"
    r"max_tokens limit|token limit exceeded|request too large",
    re.I,
)


def _scrub(text: str) -> str:
    return _SECRET_RE.sub("[REDACTED]", text).strip() or "LLM provider error"


def _retry_after(headers: Mapping[str, Any] | None) -> float | None:
    for k, raw in (headers or {}).items():
        if str(k).lower() == "retry-after":
            try:
                return v if (v := float(str(raw).strip())) >= 0.0 else None
            except ValueError:
                return None
    return None


class LLMError(AppError):
    """Base structured exception for normalized LLM provider failures."""

    default_code: ClassVar[ErrorCode] = ErrorCode.INTERNAL_ERROR
    default_message: ClassVar[str] = "LLM provider error"
    default_retryable: ClassVar[bool] = False
    default_http_status: ClassVar[int] = 500

    def __init__(
        self,
        message: str | None = None,
        *,
        code: ErrorCode | None = None,
        provider: str | None = None,
        model: str | None = None,
        status_code: int | None = None,
        retry_after: float | None = None,
        retryable: bool | None = None,
        http_status: int | None = None,
        hint: str | None = None,
        details: JsonDict | None = None,
    ) -> None:
        raw = {
            "provider": provider,
            "model": model,
            "status_code": status_code,
            "retry_after": retry_after,
        }
        meta: JsonDict = {k: v for k, v in raw.items() if v is not None}
        if details:
            meta.update(details)
        if code is None and status_code == 403 and isinstance(self, LLMAuthError):
            code, http_status = ErrorCode.AUTH_FORBIDDEN, http_status or 403
        elif http_status is None and isinstance(self, LLMBadRequestError):
            http_status = status_code if status_code in {400, 404, 422} else None
        super().__init__(
            self.default_code if code is None else code,
            _scrub(self.default_message if message is None else message),
            details=meta,
            hint=hint,
            retryable=self.default_retryable if retryable is None else retryable,
            http_status=http_status or self.default_http_status,
        )
        self.provider, self.model = provider, model
        self.status_code, self.retry_after = status_code, retry_after


class LLMRateLimitedError(LLMError):
    """Retryable error raised on provider RPM/TPM rate limits."""

    default_code, default_http_status = ErrorCode.LLM_RATE_LIMITED, 429
    default_message, default_retryable = "LLM provider rate limit exceeded", True


class LLMOverloadedError(LLMError):
    """Retryable error raised on 5xx/529 provider overload responses."""

    default_code, default_http_status = ErrorCode.LLM_OVERLOADED, 503
    default_message, default_retryable = "LLM provider is temporarily overloaded", True


class LLMContextTooLongError(LLMError):
    """Non-retryable error raised when input exceeds context window."""

    default_code, default_http_status = ErrorCode.LLM_CONTEXT_TOO_LONG, 422
    default_message = "Prompt exceeds the model context window"


class LLMAuthError(LLMError):
    """Non-retryable error raised on invalid credentials or access."""

    default_code, default_http_status = ErrorCode.AUTH_UNAUTHORIZED, 401
    default_message = "LLM provider authentication or authorization failed"


class LLMBadRequestError(LLMError):
    """Non-retryable error raised when provider rejects malformed payloads."""

    default_code, default_http_status = ErrorCode.VALIDATION_ERROR, 422
    default_message = "LLM provider rejected invalid request payload"


class LLMTimeoutError(LLMError):
    """Retryable error raised when an LLM request or read times out."""

    default_code, default_http_status = ErrorCode.LLM_OVERLOADED, 504
    default_message, default_retryable = "LLM provider request timed out", True


class LLMConnectionError(LLMError):
    """Retryable error raised for transient network connection failures."""

    default_code, default_http_status = ErrorCode.LLM_OVERLOADED, 503
    default_message, default_retryable = (
        "Transient network failure contacting LLM",
        True,
    )


_STATUS_MAP: Final[dict[int, tuple[type[LLMError], bool]]] = {
    401: (LLMAuthError, False),
    403: (LLMAuthError, False),
    413: (LLMContextTooLongError, False),
    429: (LLMRateLimitedError, True),
    504: (LLMTimeoutError, True),
}
_NAME_RULES: Final[tuple[tuple[tuple[str, ...], type[LLMError], bool], ...]] = (
    (("Connection", "ConnectError", "NetworkError"), LLMConnectionError, False),
    (("RateLimit",), LLMRateLimitedError, True),
    (("Overloaded",), LLMOverloadedError, True),
    (("Authentication", "PermissionDenied"), LLMAuthError, False),
    (("BadRequest", "InvalidArgument"), LLMBadRequestError, False),
)


def _make(
    c: type[LLMError],
    m: str,
    p: str | None,
    md: str | None,
    st: int | None,
    ra: float | None = None,
) -> LLMError:
    return c(m, provider=p, model=md, status_code=st, retry_after=ra)


def map_http_status_error(
    status_code: int,
    message: str,
    *,
    provider: str | None = None,
    model: str | None = None,
    headers: Mapping[str, Any] | None = None,
    error_code: str | None = None,
) -> LLMError:
    """Map HTTP status, headers, and message into a typed LLMError."""
    ra, ecu = _retry_after(headers), (error_code or "").upper()
    cls: type[LLMError] = LLMBadRequestError
    use_ra = False
    if entry := _STATUS_MAP.get(status_code):
        cls, use_ra = entry
    elif _CTX_RE.search(f"{error_code or ''} {message}"):
        cls = LLMContextTooLongError
    elif ecu == "RESOURCE_EXHAUSTED":
        cls, use_ra = LLMRateLimitedError, True
    elif status_code >= 500:
        cls, use_ra = LLMOverloadedError, True
    return _make(cls, message, provider, model, status_code, ra if use_ra else None)


def _extract_meta(
    exc: BaseException,
) -> tuple[int | None, Mapping[str, Any] | None, str | None, float | None]:
    resp = getattr(exc, "response", None)
    st: int | None = None
    for obj, attr in ((exc, "status_code"), (exc, "code"), (resp, "status_code")):
        if isinstance(v := getattr(obj, attr, None), int) and not isinstance(v, bool):
            st = v
            break
    raw_h = getattr(exc, "headers", None) or getattr(resp, "headers", None)
    hdrs = raw_h if isinstance(raw_h, Mapping) else None
    ec = next(
        (
            v
            for a in ("status", "type", "code")
            if isinstance(v := getattr(exc, a, None), str) and v
        ),
        None,
    )
    body = getattr(exc, "body", None)
    if ec is None and isinstance(body, Mapping):
        nested = body.get("error")
        src: Mapping[str, Any] = nested if isinstance(nested, Mapping) else body
        raw_ec = src.get("code") or src.get("type")
        ec = raw_ec if isinstance(raw_ec, str) and raw_ec else None
    ra = getattr(exc, "retry_after", None)
    return (
        st,
        hdrs,
        ec,
        float(ra) if isinstance(ra, int | float) else _retry_after(hdrs),
    )


def map_provider_error(
    exc: BaseException, *, provider: str | None = None, model: str | None = None
) -> LLMError:
    """Convert any provider SDK, HTTP, or timeout error into an LLMError."""
    if isinstance(exc, LLMError):
        return exc
    cls_n, msg = type(exc).__name__, str(exc) or type(exc).__name__
    st, hdrs, ec, ra = _extract_meta(exc)
    ecu = (ec or "").upper()
    is_to = isinstance(exc, TimeoutError | asyncio.TimeoutError)
    if is_to or "Timeout" in cls_n or ecu == "DEADLINE_EXCEEDED":
        return _make(LLMTimeoutError, msg, provider, model, st, ra)
    if isinstance(exc, ConnectionError):
        return _make(LLMConnectionError, msg, provider, model, st)
    if st is not None:
        return map_http_status_error(
            st, msg, provider=provider, model=model, headers=hdrs, error_code=ec
        )
    cls: type[LLMError] = LLMError
    use_ra = False
    if _CTX_RE.search(f"{ec or ''} {msg}"):
        cls = LLMContextTooLongError
    elif ecu == "RESOURCE_EXHAUSTED":
        cls, use_ra = LLMRateLimitedError, True
    elif hit := next(
        ((c, r) for keys, c, r in _NAME_RULES if any(k in cls_n for k in keys)), None
    ):
        cls, use_ra = hit
    elif "overloaded" in msg.lower():
        cls, use_ra = LLMOverloadedError, True
    return _make(cls, msg, provider, model, st, ra if use_ra else None)


RateLimited, Overloaded = LLMRateLimitedError, LLMOverloadedError
ContextTooLong, AuthError = LLMContextTooLongError, LLMAuthError
BadRequest, Timeout = LLMBadRequestError, LLMTimeoutError
