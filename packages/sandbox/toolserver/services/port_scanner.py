"""Localhost TCP listening port scanner inside the sandbox container.

Callers: Toolserver ports router and expose_port verification checks.
Constraints: Uses Linux /proc/net/tcp* natively with optional psutil PID enrichment.
"""

from __future__ import annotations

import importlib
import ipaddress
from dataclasses import dataclass
from pathlib import Path

from packages.contracts.sandbox import ResourceLimits

_TCP_LISTEN_STATE = "0A"


@dataclass(frozen=True, slots=True)
class ListeningPort:
    """Discovered TCP listening socket inside the sandbox."""

    port: int
    host: str
    protocol: str
    pid: int | None = None
    process_name: str | None = None


def _decode_proc_ip(hex_ip: str, ipv6: bool) -> str:
    raw = bytes.fromhex(hex_ip)
    if not ipv6:
        return str(ipaddress.IPv4Address(raw[::-1]))
    words = [raw[i : i + 4][::-1] for i in range(0, 16, 4)]
    return str(ipaddress.IPv6Address(b"".join(words)))


def parse_proc_net_tcp(content: str, *, ipv6: bool = False) -> list[tuple[str, int]]:
    """Parse /proc/net/tcp or /proc/net/tcp6 text into (host, port) LISTEN pairs."""
    pairs: list[tuple[str, int]] = []
    for line in content.splitlines()[1:]:
        cols = line.split()
        if len(cols) < 4 or cols[3].upper() != _TCP_LISTEN_STATE:
            continue
        hex_host, hex_port = cols[1].split(":", maxsplit=1)
        pairs.append((_decode_proc_ip(hex_host, ipv6=ipv6), int(hex_port, 16)))
    return pairs


def _psutil_pid_map() -> dict[int, tuple[int, str]]:
    try:
        psutil = importlib.import_module("psutil")
    except ImportError:
        return {}
    mapping: dict[int, tuple[int, str]] = {}
    for conn in psutil.net_connections(kind="tcp"):
        if conn.status == "LISTEN" and conn.laddr and conn.pid:
            try:
                name = psutil.Process(conn.pid).name()
            except Exception:
                name = None
            if name:
                mapping[conn.laddr.port] = (conn.pid, name)
    return mapping


def scan_listening_ports(
    exclude_ports: set[int] | None = None,
) -> list[ListeningPort]:
    """Return sorted listening TCP ports visible in this sandbox."""
    _ = ResourceLimits()
    excluded = {8080} if exclude_ports is None else exclude_ports
    pid_map = _psutil_pid_map()
    seen: dict[int, ListeningPort] = {}

    for proc_file, ipv6 in (
        (Path("/proc/net/tcp"), False),
        (Path("/proc/net/tcp6"), True),
    ):
        if not proc_file.is_file():
            continue
        for host, port in parse_proc_net_tcp(
            proc_file.read_text(encoding="utf-8", errors="replace"), ipv6=ipv6
        ):
            if port in excluded or port in seen:
                continue
            pid_info = pid_map.get(port)
            seen[port] = ListeningPort(
                port=port,
                host=host,
                protocol="tcp6" if ipv6 else "tcp",
                pid=pid_info[0] if pid_info else None,
                process_name=pid_info[1] if pid_info else None,
            )
    return [seen[p] for p in sorted(seen)]


__all__ = ["ListeningPort", "parse_proc_net_tcp", "scan_listening_ports"]
