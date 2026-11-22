"""Safe HTTP request builder for spec-driven connector tools.

Callers: SpecConnector tool handlers.
Constraints: Rejects path traversal (.., %2e%2e), full URL injection, and CRLF
header/query injection.
"""

from __future__ import annotations

import re
import urllib.parse
from dataclasses import dataclass, field
from typing import Any, Final

from packages.connectors.spec_engine.schema import SpecToolDef

_SCHEME_RE: Final[re.Pattern[str]] = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")
_CRLF_RE: Final[re.Pattern[str]] = re.compile(r"[\r\n]|%0d|%0a", re.IGNORECASE)
_PLACEHOLDER_RE: Final[re.Pattern[str]] = re.compile(r"\{([a-zA-Z_][a-zA-Z0-9_]*)\}")


class UnsafeRequestError(ValueError):
    """Raised when request parameters or templates attempt injection/traversal."""


@dataclass(frozen=True, slots=True)
class BuiltRequest:
    """Validated HTTP request ready for ConnectorHttpClient."""

    method: str
    url: str
    headers: dict[str, str] = field(default_factory=dict)
    params: dict[str, Any] = field(default_factory=dict)
    json_body: Any = None


def _reject_crlf(value: str, *, context: str) -> None:
    if "\x00" in value or _CRLF_RE.search(value):
        raise UnsafeRequestError(f"CRLF or null-byte injection detected in {context}")


def _validate_path_segment_or_template(value: str, *, context: str) -> None:
    _reject_crlf(value, context=context)
    decoded = urllib.parse.unquote(value)
    decoded_twice = urllib.parse.unquote(decoded)
    for candidate in (value, decoded, decoded_twice):
        lower = candidate.lower()
        if ".." in candidate or "\\" in candidate:
            raise UnsafeRequestError(f"Path traversal detected in {context}: {value!r}")
        if (
            lower.startswith("http://")
            or lower.startswith("https://")
            or lower.startswith("//")
            or _SCHEME_RE.match(candidate)
        ):
            raise UnsafeRequestError(
                f"Full URL injection detected in {context}: {value!r}"
            )


def validate_base_url(base_url: str) -> str:
    """Validate connector base_url uses https:// (or localhost http://)."""
    _reject_crlf(base_url, context="base_url")
    parsed = urllib.parse.urlparse(base_url)
    if parsed.scheme not in {"https", "http"} or not parsed.netloc:
        raise UnsafeRequestError(f"Invalid base_url: {base_url!r}")
    if parsed.scheme == "http" and parsed.hostname not in {
        "localhost",
        "127.0.0.1",
        "::1",
    }:
        raise UnsafeRequestError(f"Non-local base_url must use https://: {base_url!r}")
    return base_url.rstrip("/")


def _render_template_value(
    template: Any, args: dict[str, Any], used_keys: set[str]
) -> Any:
    if isinstance(template, str):
        exact = _PLACEHOLDER_RE.fullmatch(template)
        if exact:
            key = exact.group(1)
            if key in args:
                used_keys.add(key)
                return args[key]
            return None

        def _sub(match: re.Match[str]) -> str:
            key = match.group(1)
            if key not in args:
                raise UnsafeRequestError(f"Missing required template arg: {key!r}")
            used_keys.add(key)
            val = str(args[key])
            _reject_crlf(val, context=f"arg:{key}")
            return val

        return _PLACEHOLDER_RE.sub(_sub, template)
    if isinstance(template, dict):
        rendered: dict[str, Any] = {}
        for k, v in template.items():
            rv = _render_template_value(v, args, used_keys)
            if rv is not None:
                rendered[k] = rv
        return rendered
    if isinstance(template, list):
        return [_render_template_value(item, args, used_keys) for item in template]
    return template


def build_http_request(
    *,
    base_url: str,
    tool: SpecToolDef,
    args: dict[str, Any],
) -> BuiltRequest:
    """Validate and construct a safe HTTP request from a SpecToolDef and args."""
    clean_base = validate_base_url(base_url)
    _validate_path_segment_or_template(tool.path, context="tool.path")

    used_keys: set[str] = set()

    def _sub_path(match: re.Match[str]) -> str:
        key = match.group(1)
        if key not in args:
            raise UnsafeRequestError(f"Missing path parameter: {key!r}")
        used_keys.add(key)
        raw_val = str(args[key])
        _validate_path_segment_or_template(raw_val, context=f"path_arg:{key}")
        return urllib.parse.quote(raw_val, safe="")

    rendered_path = _PLACEHOLDER_RE.sub(_sub_path, tool.path)
    _validate_path_segment_or_template(rendered_path, context="rendered_path")
    if rendered_path and not rendered_path.startswith("/"):
        rendered_path = f"/{rendered_path}"
    url = f"{clean_base}{rendered_path}"

    headers: dict[str, str] = {}
    for hk, hv in tool.headers.items():
        _reject_crlf(hk, context="header_name")
        rendered_hv = str(_render_template_value(hv, args, used_keys) or "")
        _reject_crlf(rendered_hv, context=f"header:{hk}")
        headers[hk] = rendered_hv

    params: dict[str, Any] = {}
    for pk, pv in tool.query_params.items():
        _reject_crlf(pk, context="query_param_name")
        rendered_pv = _render_template_value(pv, args, used_keys)
        if rendered_pv is not None:
            _reject_crlf(str(rendered_pv), context=f"query_param:{pk}")
            params[pk] = rendered_pv

    json_body: Any = None
    if tool.body_template is not None:
        json_body = _render_template_value(tool.body_template, args, used_keys)

    remaining = {k: v for k, v in args.items() if k not in used_keys and v is not None}
    if tool.method in {"GET", "DELETE"}:
        for k, v in remaining.items():
            _reject_crlf(str(k), context="query_arg_name")
            _reject_crlf(str(v), context=f"query_arg:{k}")
            params.setdefault(k, v)
    elif json_body is None and remaining:
        json_body = remaining

    return BuiltRequest(
        method=tool.method,
        url=url,
        headers=headers,
        params=params,
        json_body=json_body,
    )


__all__ = [
    "BuiltRequest",
    "UnsafeRequestError",
    "build_http_request",
    "validate_base_url",
]
