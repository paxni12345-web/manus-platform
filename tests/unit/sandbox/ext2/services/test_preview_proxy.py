"""Tests for preview proxy header/cookie stripping."""

from __future__ import annotations

from datetime import UTC, datetime

from packages.sandbox.ext2.services.preview_proxy import PreviewProxy, ProxyRequest
from packages.sandbox.ext2.services.preview_server import PreviewServer


def test_platform_cookies_never_leak_into_preview_page() -> None:
    t0 = datetime(2026, 1, 1, 10, 0, 0, tzinfo=UTC)
    server = PreviewServer()
    spec, token = server.create_preview(
        task_id="task-p",
        owner_id="alice",
        port=5173,
        ttl_seconds=300,
        now=t0,
    )
    proxy = PreviewProxy(server)

    resp = proxy.forward(
        ProxyRequest(
            preview_id=spec.preview_id,
            requester_id="alice",
            token=token,
            headers={
                "Cookie": "platform_session=secret123",
                "Authorization": "Bearer platform-jwt",
                "X-Platform-User": "alice",
                "Accept": "text/html",
            },
        ),
        upstream_response_headers={
            "Content-Type": "text/html",
            "Set-Cookie": "evil=1",
        },
        now=t0,
    )

    assert "Cookie" not in resp.forwarded_headers
    assert "Authorization" not in resp.forwarded_headers
    assert "X-Platform-User" not in resp.forwarded_headers
    assert resp.forwarded_headers == {"Accept": "text/html"}
    assert "Set-Cookie" not in resp.response_headers
    assert "sandbox" in resp.response_headers["Content-Security-Policy"]
