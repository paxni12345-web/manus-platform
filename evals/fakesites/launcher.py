"""Multi-site loopback launcher with clean context-manager shutdown.

Callers: E31 browser eval harnesses, integration tests, unit tests.
Constraints: Binds 127.0.0.1 ephemeral ports only; guarantees zero port leaks.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import TracebackType

from evals.fakesites.framework import FakeSiteApp, FakeSiteServer
from packages.contracts.common import JsonDict


@dataclass(frozen=True, slots=True)
class LaunchedSite:
    """Running fakesite handle with its ephemeral loopback URL."""

    site_id: str
    base_url: str
    server: FakeSiteServer


class FakeSiteLauncher:
    """Launches multiple FakeSiteApp instances on ephemeral loopback ports."""

    def __init__(
        self,
        apps: Mapping[str, FakeSiteApp],
        *,
        host: str = "127.0.0.1",
    ) -> None:
        self._apps = dict(apps)
        self._host = host
        self._sites: dict[str, LaunchedSite] = {}

    def start_all(self) -> dict[str, str]:
        """Start all registered fakesite servers; roll back cleanly on failure."""
        if self._sites:
            return self.urls()
        try:
            for site_id, app in self._apps.items():
                server = FakeSiteServer(app, host=self._host, port=0)
                base_url = server.start()
                self._sites[site_id] = LaunchedSite(
                    site_id=site_id, base_url=base_url, server=server
                )
        except Exception:
            self.stop_all()
            raise
        return self.urls()

    def stop_all(self) -> None:
        """Stop all running fakesite servers, suppressing individual close errors."""
        errors: list[Exception] = []
        for site in list(self._sites.values()):
            try:
                site.server.stop()
            except Exception as exc:  # pragma: no cover - defensive cleanup
                errors.append(exc)
        self._sites.clear()
        if errors:
            raise errors[0]

    def urls(self) -> dict[str, str]:
        """Return mapping of site_id -> http://127.0.0.1:<port>."""
        return {sid: site.base_url for sid, site in self._sites.items()}

    def get(self, site_id: str) -> LaunchedSite:
        """Return LaunchedSite handle for `site_id` or raise KeyError."""
        return self._sites[site_id]

    def inspect(self, site_id: str) -> JsonDict:
        """Return ground-truth StateInspector snapshot for `site_id`."""
        return self._sites[site_id].server.app.inspector.snapshot()

    def __enter__(self) -> FakeSiteLauncher:
        self.start_all()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.stop_all()


def launch_sites(
    apps: Mapping[str, FakeSiteApp], *, host: str = "127.0.0.1"
) -> FakeSiteLauncher:
    """Create a FakeSiteLauncher context manager for the given site apps."""
    return FakeSiteLauncher(apps, host=host)


__all__ = ["FakeSiteLauncher", "LaunchedSite", "launch_sites"]
