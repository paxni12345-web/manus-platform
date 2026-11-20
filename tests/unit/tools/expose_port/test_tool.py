"""Unit tests for packages/tools/expose_port/tool.py (unlistening port, 4h expiry)."""

from __future__ import annotations

from typing import Any

import pytest

from packages.contracts.common import JsonDict
from packages.contracts.errors import ErrorCode
from packages.tools.base import ToolContext
from packages.tools.errors import PolicyDenied
from packages.tools.expose_port import (
    DEFAULT_PREVIEW_TTL_SECONDS,
    ExposePortTool,
    verify_preview_url,
)


class _PortSandbox:
    def __init__(self, listening_ports: list[int]) -> None:
        self._ports = listening_ports

    async def list_ports(self) -> list[JsonDict]:
        return [{"port": p, "proto": "tcp", "pid": 100} for p in self._ports]

    async def request(
        self, method: str, path: str, *, json_body: Any = None, **_: Any
    ) -> JsonDict:
        del method, path
        port = int((json_body or {}).get("port", 0))
        is_up = port in self._ports
        return {"port": port, "reachable": is_up, "listening": is_up}


@pytest.mark.asyncio
async def test_expose_port_rejects_unlistening_and_reserved_ports() -> None:
    """Returns VALIDATION_ERROR when target port is not listening; blocks port 8080."""
    sandbox = _PortSandbox(listening_ports=[3000])
    tool = ExposePortTool(signing_secret="test-secret-key")
    ctx = ToolContext(task_id="t_port1", sandbox_id="sbx_1", sandbox=sandbox)  # type: ignore[arg-type]

    res = await tool.run(tool.validate_args({"port": 5173, "label": "Vite"}), ctx)
    assert res.ok is False
    assert res.error is not None
    assert res.error.code == ErrorCode.VALIDATION_ERROR
    assert "5173" in res.error.message

    with pytest.raises(PolicyDenied):
        await tool.run(tool.validate_args({"port": 8080}), ctx)


@pytest.mark.asyncio
async def test_expose_port_issues_4h_signed_url_and_expires_after_ttl() -> None:
    """Issues a 4-hour signed preview URL that is valid before and invalid after TTL."""
    now = 1_700_000_000
    secret = "unit-test-hmac-secret"
    sandbox = _PortSandbox(listening_ports=[3000])
    tool = ExposePortTool(signing_secret=secret, clock=lambda: now)
    ctx = ToolContext(task_id="t_port2", sandbox_id="sbx_42", sandbox=sandbox)  # type: ignore[arg-type]

    res = await tool.run(tool.validate_args({"port": 3000, "label": "Web App"}), ctx)
    assert res.ok is True
    assert isinstance(res.output, dict)
    preview_url = str(res.output["preview_url"])
    assert res.output["ttl_seconds"] == DEFAULT_PREVIEW_TTL_SECONDS == 14_400
    assert res.output["expires_at"] == now + 14_400
    assert "/p/sbx_42/3000/" in preview_url

    assert verify_preview_url(preview_url, secret=secret, now=now + 3600) is True
    assert verify_preview_url(preview_url, secret=secret, now=now + 14_400) is True
    assert verify_preview_url(preview_url, secret=secret, now=now + 14_401) is False
