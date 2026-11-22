"""Deterministic local HTTP & in-memory web server framework for 40 synthetic sites.

Callers: evals/fakesites/sites/*/server.py, evals/fakesites/launcher.py, tests.
Constraints: Binds 127.0.0.1 ephemeral port only; seeded RNG; zero external traffic.
"""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlparse

from evals.fakesites.faults import FaultConfig, FaultInjector
from evals.fakesites.state_inspector import StateInspector
from packages.contracts.common import JsonDict


@dataclass(frozen=True, slots=True)
class SiteResponse:
    """Normalized HTTP response returned by FakeSiteApp routes."""

    status: int = 200
    body: str = ""
    content_type: str = "text/html; charset=utf-8"
    headers: dict[str, str] = field(default_factory=dict)


RouteHandler = Callable[[str, dict[str, list[str]], JsonDict], SiteResponse]


class FakeSiteApp:
    """In-process deterministic router with faults and ground-truth inspector."""

    def __init__(
        self,
        site_id: str,
        *,
        faults: FaultConfig | None = None,
        clock_epoch: int = 1700000000,
    ) -> None:
        self.site_id = site_id
        self.faults = FaultInjector(faults)
        self.inspector = StateInspector(site_id)
        self.clock_epoch = clock_epoch
        self._routes: dict[tuple[str, str], RouteHandler] = {}
        self._request_count = 0

    def route(self, method: str, path: str, handler: RouteHandler) -> None:
        """Register a route handler for (HTTP method, path)."""
        self._routes[(method.upper(), path)] = handler

    def dispatch(
        self,
        method: str,
        raw_path: str,
        body: bytes | JsonDict | None = None,
        *,
        sleep_on_delay: bool = False,
    ) -> SiteResponse:
        """Route a synthetic request deterministically through FaultInjector."""
        parsed = urlparse(raw_path)
        path = parsed.path or "/"
        query = parse_qs(parsed.query)
        idx = self._request_count
        self._request_count += 1

        if sleep_on_delay and self.faults.config.slow_delay_ms > 0:
            time.sleep(self.faults.config.slow_delay_ms / 1000.0)

        if self.faults.should_fail_500(idx, path):
            self.inspector.record_event("fault_500", {"path": path, "idx": idx})
            return SiteResponse(status=500, body="Synthetic 500 Fault")

        payload: JsonDict = {}
        if isinstance(body, dict):
            payload = dict(body)
        elif isinstance(body, bytes) and body:
            text = body.decode("utf-8", errors="replace")
            try:
                decoded = json.loads(text)
                if isinstance(decoded, dict):
                    payload = decoded
            except json.JSONDecodeError:
                payload = {
                    k: v[0] if len(v) == 1 else v for k, v in parse_qs(text).items()
                }

        handler = self._routes.get((method.upper(), path))
        if handler is None:
            return SiteResponse(status=404, body=f"Not Found: {path}")

        resp = handler(path, query, payload)
        if "text/html" in resp.content_type:
            patched = self.faults.apply_dom_traits(
                resp.body, suffix=f"s{self.faults.config.seed}"
            )
            return SiteResponse(
                resp.status, patched, resp.content_type, dict(resp.headers)
            )
        return resp


class FakeSiteServer:
    """Thread-backed loopback HTTP server wrapping FakeSiteApp on port 0."""

    def __init__(
        self, app: FakeSiteApp, *, host: str = "127.0.0.1", port: int = 0
    ) -> None:
        self.app = app
        self._host = host
        self._port = port
        self._httpd: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    @property
    def base_url(self) -> str:
        """Return active http://127.0.0.1:<port> URL after start()."""
        if self._httpd is None:
            raise RuntimeError("FakeSiteServer is not started")
        addr = self._httpd.server_address
        host = addr[0].decode() if isinstance(addr[0], bytes) else str(addr[0])
        return f"http://{host}:{addr[1]}"

    def start(self) -> str:
        """Bind loopback port, launch daemon server thread, and return base URL."""
        if self._httpd is not None:
            return self.base_url
        app = self.app

        class _Handler(BaseHTTPRequestHandler):
            def _handle(self, method: str) -> None:
                length = int(self.headers.get("Content-Length", "0") or 0)
                raw = self.rfile.read(length) if length > 0 else b""
                resp = app.dispatch(method, self.path, raw, sleep_on_delay=True)
                data = resp.body.encode("utf-8")
                self.send_response(resp.status)
                self.send_header("Content-Type", resp.content_type)
                self.send_header("Content-Length", str(len(data)))
                for hk, hv in resp.headers.items():
                    self.send_header(hk, hv)
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self) -> None:
                self._handle("GET")

            def do_POST(self) -> None:
                self._handle("POST")

            def log_message(self, format: str, *args: Any) -> None:
                return

        self._httpd = ThreadingHTTPServer((self._host, self._port), _Handler)
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()
        return self.base_url

    def stop(self) -> None:
        """Shut down HTTP server and close socket cleanly without port leaks."""
        if self._httpd is not None:
            self._httpd.shutdown()
            self._httpd.server_close()
            self._httpd = None
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None


__all__ = ["FakeSiteApp", "FakeSiteServer", "RouteHandler", "SiteResponse"]
