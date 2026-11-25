"""IP allowlist enforcement middleware with trusted-proxy header validation.

Callers: apps.api, org-scoped routes, and ip_allowlist middleware unit tests.
Constraints: X-Forwarded-For is trusted ONLY when peer IP is in trusted_proxies.
"""

from __future__ import annotations

import ipaddress
from collections.abc import Awaitable, Callable
from typing import Any

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from packages.contracts.enterprise import IpAllowlist


def _in_networks(ip_str: str, cidrs: list[str] | tuple[str, ...]) -> bool:
    try:
        addr = ipaddress.ip_address(ip_str.strip())
    except ValueError:
        return False
    for cidr in cidrs:
        try:
            if addr in ipaddress.ip_network(cidr, strict=False):
                return True
        except ValueError:
            continue
    return False


def resolve_client_ip(
    *,
    peer_ip: str,
    forwarded_for: str | None,
    trust_proxy_headers: bool,
    trusted_proxies: tuple[str, ...] = ("127.0.0.1/32", "10.0.0.0/8"),
) -> str:
    """Resolve effective client IP; trust X-Forwarded-For only from trusted proxies."""
    if trust_proxy_headers and forwarded_for and _in_networks(peer_ip, trusted_proxies):
        first = forwarded_for.split(",", 1)[0].strip()
        if first:
            return first
    return peer_ip


class IpAllowlistMiddleware(BaseHTTPMiddleware):
    """Enforce per-organization IP allowlists before requests reach route handlers."""

    def __init__(
        self,
        app: Any,
        *,
        allowlist_lookup: Callable[[str], IpAllowlist | None],
        trusted_proxies: tuple[str, ...] = ("127.0.0.1/32", "10.0.0.0/8"),
    ) -> None:
        super().__init__(app)
        self._lookup = allowlist_lookup
        self._trusted_proxies = trusted_proxies

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """Check caller IP against org allowlist when X-Org-Id is present."""
        if request.url.path.endswith("/ip-allowlist/recover"):
            return await call_next(request)
        org_id = request.headers.get("X-Org-Id")
        if not org_id:
            return await call_next(request)
        allowlist = self._lookup(org_id)
        if allowlist is None or not allowlist.cidrs:
            return await call_next(request)
        peer_ip = request.client.host if request.client else ""
        client_ip = resolve_client_ip(
            peer_ip=peer_ip,
            forwarded_for=request.headers.get("X-Forwarded-For"),
            trust_proxy_headers=allowlist.trust_proxy_headers,
            trusted_proxies=self._trusted_proxies,
        )
        if not _in_networks(client_ip, allowlist.cidrs):
            return JSONResponse(
                status_code=403,
                content={
                    "error": {
                        "code": "AUTH_FORBIDDEN",
                        "message": (
                            f"Client IP {client_ip or 'unknown'} "
                            "is not in organization allowlist."
                        ),
                    }
                },
            )
        return await call_next(request)


__all__ = ["IpAllowlistMiddleware", "resolve_client_ip"]
