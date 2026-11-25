"""Short-lived token preview proxy that strips platform cookies and headers."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from packages.sandbox.ext2.services.preview_server import PreviewServer

_STRIPPED_REQUEST_HEADERS = frozenset(
    {
        "cookie",
        "authorization",
        "proxy-authorization",
        "x-platform-session",
        "x-platform-auth",
        "x-csrf-token",
        "x-api-key",
    }
)

_STRIPPED_RESPONSE_HEADERS = frozenset(
    {
        "set-cookie",
        "x-platform-session",
    }
)


@dataclass(frozen=True, slots=True)
class ProxyRequest:
    """Incoming HTTP request to a sandbox preview proxy."""

    preview_id: str
    requester_id: str
    token: str
    method: str = "GET"
    path: str = "/"
    headers: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ProxyResponse:
    """Sanitized forwarded request metadata and response headers."""

    status_code: int
    target_url: str
    forwarded_headers: dict[str, str]
    response_headers: dict[str, str]


class PreviewProxy:
    """Authenticate preview requests and strip sensitive platform headers."""

    def __init__(self, server: PreviewServer) -> None:
        self._server = server

    def forward(
        self,
        request: ProxyRequest,
        *,
        upstream_response_headers: dict[str, str] | None = None,
        now: datetime | None = None,
    ) -> ProxyResponse:
        """Validate preview token and strip platform cookies/auth headers."""
        spec = self._server.authorize(
            request.preview_id,
            requester_id=request.requester_id,
            raw_token=request.token,
            now=now,
        )
        sanitized_req = {
            k: v
            for k, v in request.headers.items()
            if not _is_sensitive_request_header(k)
        }
        sanitized_resp = {
            k: v
            for k, v in (upstream_response_headers or {}).items()
            if k.lower() not in _STRIPPED_RESPONSE_HEADERS
        }
        sanitized_resp["Content-Security-Policy"] = (
            f"sandbox {spec.sandbox_attr}".strip()
        )
        return ProxyResponse(
            status_code=200,
            target_url=f"{spec.target_url}{request.path}",
            forwarded_headers=sanitized_req,
            response_headers=sanitized_resp,
        )


def _is_sensitive_request_header(name: str) -> bool:
    lowered = name.lower()
    return lowered in _STRIPPED_REQUEST_HEADERS or lowered.startswith("x-platform-")
