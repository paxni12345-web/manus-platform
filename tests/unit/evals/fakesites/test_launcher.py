"""Unit tests for evals/fakesites/launcher.py multi-site port lifecycle."""

from __future__ import annotations

import socket
import urllib.error
import urllib.request
from urllib.parse import urlparse

import pytest

from evals.fakesites import FakeSiteApp, SiteResponse
from evals.fakesites.launcher import launch_sites


def _make_site(site_id: str) -> FakeSiteApp:
    app = FakeSiteApp(site_id)
    app.route("GET", "/", lambda p, q, b: SiteResponse(body=f"<h1>{site_id}</h1>"))
    return app


def test_launcher_starts_multiple_sites_and_releases_ports_on_exit() -> None:
    apps = {"alpha": _make_site("alpha"), "beta": _make_site("beta")}
    ports: list[int] = []

    with launch_sites(apps) as launcher:
        urls = launcher.urls()
        assert set(urls) == {"alpha", "beta"}
        assert urls["alpha"] != urls["beta"]

        for sid, url in urls.items():
            parsed = urlparse(url)
            assert parsed.hostname == "127.0.0.1"
            assert parsed.port is not None
            ports.append(parsed.port)
            with urllib.request.urlopen(url) as resp:  # noqa: S310
                assert resp.status == 200
                assert sid in resp.read().decode("utf-8")

        assert launcher.inspect("alpha")["site_id"] == "alpha"

    # After context exit, all servers must be stopped and ports re-bindable
    assert launcher.urls() == {}
    for port in ports:
        with pytest.raises(urllib.error.URLError):
            urllib.request.urlopen(f"http://127.0.0.1:{port}", timeout=1.0)  # noqa: S310
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind(("127.0.0.1", port))
