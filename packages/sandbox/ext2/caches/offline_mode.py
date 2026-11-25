"""Air-gapped offline sandbox mode with preinstalled packages and zero egress."""

from __future__ import annotations

from dataclasses import dataclass, field


class OfflineNetworkViolationError(PermissionError):
    """Raised on any attempted outbound network route in offline mode."""


@dataclass(frozen=True, slots=True)
class OfflineModeConfig:
    """Configuration for a confidential air-gapped sandbox."""

    preinstalled_packages: frozenset[str]
    allow_loopback: bool = True
    egress_routes: tuple[str, ...] = ()


@dataclass(slots=True)
class OfflineSandboxSession:
    """Enforces zero outbound network routes while exposing preinstalled packages."""

    sandbox_id: str
    config: OfflineModeConfig
    blocked_attempts: list[str] = field(default_factory=list)

    def active_egress_routes(self) -> tuple[str, ...]:
        """Return active outbound routes (always empty in offline mode)."""
        return ()

    def attempt_connect(self, destination: str) -> None:
        """Reject any non-loopback network connection."""
        normalized = destination.strip().lower()
        if self.config.allow_loopback and normalized in {
            "127.0.0.1",
            "localhost",
            "::1",
        }:
            return
        self.blocked_attempts.append(destination)
        raise OfflineNetworkViolationError(
            f"Sandbox {self.sandbox_id} is in offline mode; "
            f"egress to {destination!r} is disabled"
        )

    def has_package(self, package_name: str) -> bool:
        """Check whether a package is preinstalled in the offline image."""
        return package_name.lower() in {
            p.lower() for p in self.config.preinstalled_packages
        }
