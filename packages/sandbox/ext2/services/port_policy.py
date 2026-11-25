"""Sandbox exposed-port allowlist and max-open-ports enforcement."""

from __future__ import annotations


class PortPolicyError(PermissionError):
    """Raised when a port is outside the allowlist or exceeds max open ports."""


class PortPolicy:
    """Enforce allowed ports and maximum concurrent open ports per sandbox."""

    def __init__(
        self,
        *,
        allowed_ports: set[int] | None = None,
        max_open_ports: int = 4,
    ) -> None:
        if max_open_ports <= 0:
            raise ValueError("max_open_ports must be positive")
        self.allowed_ports: frozenset[int] = frozenset(
            allowed_ports if allowed_ports is not None else {3000, 5173, 8000, 8080}
        )
        self.max_open_ports = max_open_ports
        self._open_ports: dict[str, set[int]] = {}

    def open_port(self, sandbox_id: str, port: int) -> None:
        """Open a port if allowed and within max_open_ports; block otherwise."""
        if port not in self.allowed_ports:
            allowed = sorted(self.allowed_ports)
            raise PortPolicyError(
                f"Port {port} is blocked; not in allowed_ports {allowed}"
            )
        ports = self._open_ports.setdefault(sandbox_id, set())
        if port not in ports and len(ports) >= self.max_open_ports:
            raise PortPolicyError(
                f"Sandbox {sandbox_id} already has {self.max_open_ports} open ports"
            )
        ports.add(port)

    def close_port(self, sandbox_id: str, port: int) -> None:
        """Close an open port for a sandbox."""
        ports = self._open_ports.get(sandbox_id)
        if ports is not None:
            ports.discard(port)

    def list_open_ports(self, sandbox_id: str) -> list[int]:
        """Return sorted open ports for a sandbox."""
        return sorted(self._open_ports.get(sandbox_id, set()))

    def enforce_and_close_disallowed(self, sandbox_id: str) -> list[int]:
        """Close any ports outside the allowlist and return the closed ports."""
        ports = self._open_ports.get(sandbox_id, set())
        disallowed = sorted(p for p in ports if p not in self.allowed_ports)
        for port in disallowed:
            ports.discard(port)
        return disallowed
