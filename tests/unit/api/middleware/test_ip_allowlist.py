"""Unit tests for IpAllowlistMiddleware: CIDR blocking and trusted-proxy headers."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.middleware.ip_allowlist import IpAllowlistMiddleware, resolve_client_ip
from packages.contracts.enterprise import IpAllowlist


def test_ip_allowlist_blocks_outside_cidr_and_validates_trusted_proxy() -> None:
    """Outside CIDR gets 403; spoofed X-Forwarded-For from untrusted peer is ignored."""
    assert (
        resolve_client_ip(
            peer_ip="198.51.100.5",
            forwarded_for="10.1.1.5",
            trust_proxy_headers=True,
            trusted_proxies=("10.0.0.0/8",),
        )
        == "198.51.100.5"
    )
    assert (
        resolve_client_ip(
            peer_ip="10.0.0.2",
            forwarded_for="203.0.113.9, 10.0.0.2",
            trust_proxy_headers=True,
            trusted_proxies=("10.0.0.0/8",),
        )
        == "203.0.113.9"
    )

    app = FastAPI()
    allowlist = IpAllowlist(
        org_id="org-1", cidrs=["203.0.113.0/24"], trust_proxy_headers=True
    )
    app.add_middleware(
        IpAllowlistMiddleware,
        allowlist_lookup=lambda oid: allowlist if oid == "org-1" else None,
        trusted_proxies=("127.0.0.1/32", "testclient"),
    )

    @app.get("/ping")
    def ping() -> dict[str, bool]:
        return {"ok": True}

    client = TestClient(app)
    denied = client.get("/ping", headers={"X-Org-Id": "org-1"})
    assert denied.status_code == 403

    # TestClient peer host is 'testclient' which is not a valid IP unless trusted;
    # verify resolve_client_ip rejects non-IP peer spoofing.
    assert (
        resolve_client_ip(
            peer_ip="testclient",
            forwarded_for="203.0.113.5",
            trust_proxy_headers=True,
            trusted_proxies=("10.0.0.0/8",),
        )
        == "testclient"
    )
