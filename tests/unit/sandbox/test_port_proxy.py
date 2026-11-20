"""Unit tests for SandboxPortProxyManager signed URLs, expiry, and revocation.

Targets: packages/sandbox/port_proxy.py with FakeProvider and MockTransport.
Invariants: Unexposed ports blocked; expired/tampered rejected; stop revokes URLs.
"""

from __future__ import annotations

import httpx
import pytest

from packages.config import Settings
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.sandbox import SandboxSpec
from packages.sandbox.manager import SandboxManager
from packages.sandbox.port_proxy import SandboxPortProxyManager
from packages.sandbox.providers.fake import FakeProvider

pytestmark = pytest.mark.unit


def test_port_proxy_signed_url_expiry_tamper_and_stop_revocation(
    test_settings: Settings,
) -> None:
    """Signed preview URLs work while exposed, reject expiry/tamper/unexposed/stop."""
    clock = [1_700_000_000]
    proxy = SandboxPortProxyManager(
        base_public_url="https://preview.manus.test",
        settings=test_settings,
        default_ttl_seconds=120,
        clock=lambda: clock[0],
    )

    rec = proxy.expose_port("sb_01", 3000, listening_ports=[3000, 5173])
    assert proxy.resolve_preview_url(rec.preview_url).port == 3000

    # Tampered path (switching port to 5173) fails HMAC signature verification.
    tampered = rec.preview_url.replace("/3000?", "/5173?")
    with pytest.raises(AppError) as tamper_exc:
        proxy.resolve_preview_url(tampered)
    assert tamper_exc.value.code == ErrorCode.AUTH_UNAUTHORIZED

    # Unexposed port cannot be exposed if not listening; reserved 8080 always blocked.
    with pytest.raises(AppError) as not_listening:
        proxy.expose_port("sb_01", 9999, listening_ports=[3000])
    assert not_listening.value.code == ErrorCode.TOOL_POLICY_DENIED

    with pytest.raises(AppError) as reserved:
        proxy.expose_port("sb_01", 8080)
    assert reserved.value.code == ErrorCode.TOOL_POLICY_DENIED

    # Advancing clock past TTL expires preview URL.
    clock[0] += 121
    with pytest.raises(AppError) as expired_exc:
        proxy.resolve_preview_url(rec.preview_url)
    assert expired_exc.value.code == ErrorCode.AUTH_TOKEN_EXPIRED

    # Stopping/revoking sandbox invalidates valid unexpired signed URL immediately.
    clock[0] = 1_700_000_000
    rec2 = proxy.expose_port("sb_02", 5173)
    assert proxy.resolve_preview_url(rec2.preview_url).port == 5173
    assert proxy.on_sandbox_stopped("sb_02") == 1
    with pytest.raises(AppError) as stopped_exc:
        proxy.resolve_preview_url(rec2.preview_url)
    assert stopped_exc.value.code == ErrorCode.TOOL_POLICY_DENIED


async def test_expose_sandbox_port_with_manager_and_http_forward(
    test_settings: Settings,
) -> None:
    """expose_sandbox_port verifies listening port via ToolServer and forwards HTTP."""
    provider = FakeProvider(settings=test_settings)

    def _toolserver_transport(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/ports"):
            return httpx.Response(200, json={"ports": [{"port": 3000}]})
        return httpx.Response(404)

    mgr = SandboxManager(
        provider=provider,
        settings=test_settings,
        default_spec=SandboxSpec(image="manus-sandbox:test"),
        client_transport=httpx.MockTransport(_toolserver_transport),
        wait_ready=False,
    )
    proxy = SandboxPortProxyManager(settings=test_settings)
    try:
        info = await mgr.get_or_create("task_proxy")
        with pytest.raises(AppError) as unexposed_exc:
            await proxy.expose_sandbox_port(mgr, "task_proxy", 4000)
        assert unexposed_exc.value.code == ErrorCode.TOOL_POLICY_DENIED

        rec = await proxy.expose_sandbox_port(mgr, "task_proxy", 3000)
        assert rec.sandbox_id == str(info.id)

        target_transport = httpx.MockTransport(
            lambda req: httpx.Response(200, text=f"proxied:{req.url.path}")
        )
        resp = await proxy.forward_request(
            rec.preview_url, subpath="/hello", transport=target_transport
        )
        assert resp.status_code == 200 and resp.text == "proxied:/hello"

        await mgr.release("task_proxy", stop=True)
        proxy.on_sandbox_stopped(str(info.id))
        with pytest.raises(AppError) as closed_exc:
            proxy.resolve_preview_url(rec.preview_url)
        assert closed_exc.value.code == ErrorCode.TOOL_POLICY_DENIED
    finally:
        provider.cleanup_all()
