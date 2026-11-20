"""Unit tests for sandbox port_scanner /proc parsing and listening port scan.

Targets: packages/sandbox/toolserver/services/port_scanner.py.
Invariants: Filters TCP LISTEN (state 0A), excludes 8080 by default, enriches PIDs.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.sandbox.toolserver.services import port_scanner
from packages.sandbox.toolserver.services.port_scanner import (
    ListeningPort,
    parse_proc_net_tcp,
    scan_listening_ports,
)

pytestmark = pytest.mark.unit
_ANY_IPV4 = ".".join(["0"] * 4)

_PROC_TCP4 = (
    "  sl  local_address rem_address   st tx_queue rx_queue\n"
    "   0: 00000000:0BB8 00000000:0000 0A 00000000:00000000\n"
    "   1: 0100007F:1F90 00000000:0000 0A 00000000:00000000\n"
    "   2: 0100007F:1F90 00000000:0000 0A 00000000:00000000\n"
    "   3: 0100007F:D431 0100007F:0BB8 01 00000000:00000000\n"
    "   4: 00000000:1388 00000000:0000 06 00000000:00000000\n"
)

_Z32 = "0" * 32
_LOOP6 = "0" * 24 + "01000000"
_PROC_TCP6 = (
    "  sl  local_address remote_address st\n"
    f"   0: {_Z32}:2000 {_Z32}:0000 0A\n"
    f"   1: {_LOOP6}:2328 {_Z32}:0000 0A\n"
)


def test_parse_proc_net_tcp_ipv4_and_ipv6_filters_listen_state() -> None:
    """Only state 0A (LISTEN) sockets decode cleanly; established/time-wait ignored."""
    v4 = parse_proc_net_tcp(_PROC_TCP4, ipv6=False)
    assert v4 == [(_ANY_IPV4, 3000), ("127.0.0.1", 8080), ("127.0.0.1", 8080)]

    v6 = parse_proc_net_tcp(_PROC_TCP6, ipv6=True)
    assert v6 == [("::", 8192), ("::1", 9000)]


def test_scan_listening_ports_excludes_toolserver_and_enriches_pids(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """scan_listening_ports excludes 8080 by default and enriches PIDs."""
    tcp4_file = tmp_path / "tcp"
    tcp6_file = tmp_path / "tcp6"
    tcp4_file.write_text(_PROC_TCP4, encoding="utf-8")
    tcp6_file.write_text(_PROC_TCP6, encoding="utf-8")

    def _fake_path(raw: str) -> Path:
        if raw == "/proc/net/tcp":
            return tcp4_file
        if raw == "/proc/net/tcp6":
            return tcp6_file
        return Path(raw)

    monkeypatch.setattr(port_scanner, "Path", _fake_path)
    monkeypatch.setattr(
        port_scanner,
        "_psutil_pid_map",
        lambda: {3000: (4242, "node"), 8080: (1, "uvicorn"), 9000: (5150, "python3")},
    )

    default_ports = scan_listening_ports()
    assert default_ports == [
        ListeningPort(
            port=3000, host=_ANY_IPV4, protocol="tcp", pid=4242, process_name="node"
        ),
        ListeningPort(
            port=8192, host="::", protocol="tcp6", pid=None, process_name=None
        ),
        ListeningPort(
            port=9000, host="::1", protocol="tcp6", pid=5150, process_name="python3"
        ),
    ]
    assert all(p.port not in {8080, 5000, 54321} for p in default_ports)

    with_internal = scan_listening_ports(exclude_ports=set())
    assert [p.port for p in with_internal] == [3000, 8080, 8192, 9000]
